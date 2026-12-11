"""
数据库 CRUD 操作模块

本模块封装所有数据库操作函数：
- get_posts: 获取文章列表
- get_post_by_id: 获取单篇文章
- create_post: 创建文章
- update_post: 更新文章
- delete_post: 删除文章

技术要点：
- 使用 SQLAlchemy 异步 API
- 支持分页查询（skip/limit）
- tags 字段使用 JSON 类型，无需手动序列化
"""

# 标准库导入
from datetime import datetime, timedelta, timezone
from typing import cast as typing_cast

# 第三方库导入
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, text, func, cast, delete
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer

# 内部模块导入
from models import BlogPost, Comment, PostLike, PostViewIP, SearchLog, SiteSettings
from schemas import BlogPostCreate, BlogPostUpdate
from utils.time import utc_now


# ========== 文章相关 CRUD ==========


def _filter_posts_by_tag(posts: list[BlogPost], tag: str) -> list[BlogPost]:
    target = tag.strip().lower()
    if not target:
        return posts
    return [
        post
        for post in posts
        if any(str(t).lower() == target for t in (post.tags or []))
    ]


async def get_posts(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
    include_scheduled: bool = False,
    tag: str | None = None,
) -> list[BlogPost]:
    """
    获取文章列表

    支持分页查询，按日期降序排序（最新的在前），可选按标签筛选（大小写不敏感）。
    默认只返回已发布的文章（date <= now）。

    Args:
        db: 数据库会话
        skip: 跳过的记录数（分页偏移），默认 0
        limit: 返回的最大记录数，默认 100
        include_scheduled: 是否包含定时发布的文章（管理员使用）
        tag: 可选标签筛选

    Returns:
        List[BlogPost]: 文章 ORM 模型列表
    """
    now = utc_now()

    # 构建查询：列表不读取大字段 content，按日期降序排列
    query = select(BlogPost).options(defer(BlogPost.content))

    # 非管理员模式下，过滤草稿与定时未发布文章
    if not include_scheduled:
        query = query.where(BlogPost.status == "published", BlogPost.date <= now)

    if tag and tag.strip():
        result = await db.execute(query.order_by(BlogPost.date.desc()))
        matched = _filter_posts_by_tag(list(result.scalars().all()), tag)
        return matched[skip : skip + limit]

    result = await db.execute(
        query.order_by(BlogPost.date.desc())  # 降序：最新的在前
        .offset(skip)  # 分页偏移
        .limit(limit)  # 返回数量限制
    )
    # 获取所有结果
    return list(result.scalars().all())


async def get_posts_count(
    db: AsyncSession, include_scheduled: bool = False, tag: str | None = None
) -> int:
    """获取文章总数，可选过滤定时发布文章与标签"""
    now = utc_now()
    if tag and tag.strip():
        query = select(BlogPost.tags)
        if not include_scheduled:
            query = query.where(BlogPost.status == "published", BlogPost.date <= now)
        result = await db.execute(query)
        target = tag.strip().lower()
        return sum(
            1
            for tags in result.scalars().all()
            if any(str(t).lower() == target for t in (tags or []))
        )

    query = select(func.count(BlogPost.id))
    if not include_scheduled:
        query = query.where(BlogPost.status == "published", BlogPost.date <= now)
    result = await db.execute(query)
    return result.scalar_one_or_none() or 0


async def get_all_tags(
    db: AsyncSession, include_scheduled: bool = False
) -> list[dict[str, int | str]]:
    """获取所有文章标签及其文章数（按文章数降序、名称升序）"""
    now = utc_now()
    query = select(BlogPost.tags)
    if not include_scheduled:
        query = query.where(BlogPost.status == "published", BlogPost.date <= now)
    result = await db.execute(query)

    counts: dict[str, int] = {}
    for tags in result.scalars().all():
        for t in tags or []:
            tag_name = str(t).strip()
            if tag_name:
                counts[tag_name] = counts.get(tag_name, 0) + 1

    return [
        {"name": name, "count": count}
        for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


async def get_post_by_id(db: AsyncSession, post_id: int) -> BlogPost | None:
    """
    根据 ID 获取单篇文章

    Args:
        db: 数据库会话
        post_id: 文章 ID

    Returns:
        Optional[BlogPost]: 找到的文章 ORM 模型，未找到返回 None
    """
    result = await db.execute(select(BlogPost).where(BlogPost.id == post_id))
    # scalar_one_or_none: 返回唯一结果或 None
    return result.scalar_one_or_none()


async def check_post_title_exists(
    db: AsyncSession, title: str, exclude_id: int | None = None
) -> bool:
    """
    检查文章标题是否已存在

    用于创建或更新文章时验证标题唯一性。

    Args:
        db: 数据库会话
        title: 要检查的标题
        exclude_id: 排除的文章 ID（更新时使用）

    Returns:
        bool: 标题已存在返回 True，不存在返回 False
    """
    query = select(BlogPost).where(BlogPost.title == title)
    if exclude_id is not None:
        query = query.where(BlogPost.id != exclude_id)
    query = query.limit(1)  # 限制只返回一条记录
    result = await db.execute(query)
    return result.scalar_one_or_none() is not None


async def create_post(
    db: AsyncSession, post: BlogPostCreate, tags: list[str] | None = None
) -> BlogPost:
    """
    创建新文章

    Args:
        db: 数据库会话
        post: 创建文章的数据（来自请求体）
        tags: 标签列表，若为 None 则使用 post.tags

    Returns:
        BlogPost: 创建的文章 ORM 模型
    """
    # 确定发布日期：如果指定了 publish_date 则使用，否则使用当前时间
    publish_date = post.publish_date if post.publish_date else utc_now()

    # 创建 ORM 模型实例
    db_post = BlogPost(
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        tags=tags or [],
        date=publish_date,
        status=post.status,
    )

    # 添加到会话并提交
    db.add(db_post)
    await db.commit()

    # 刷新以获取数据库生成的值（如 ID）
    await db.refresh(db_post)

    return db_post


async def update_post(
    db: AsyncSession,
    post_id: int,
    post_update: BlogPostUpdate,
    tags: list[str] | None = None,
) -> BlogPost | None:
    """
    更新文章

    支持部分更新，只更新提供的字段。
    如果 tags 参数提供，则同时更新标签。
    如果提供了 publish_date，则更新文章的 date 字段。

    Args:
        db: 数据库会话
        post_id: 要更新的文章 ID
        post_update: 更新数据（部分更新）
        tags: 可选的新标签列表

    Returns:
        Optional[BlogPost]: 更新后的文章，未找到返回 None
    """
    # 先获取原文章
    db_post = await get_post_by_id(db, post_id)
    if not db_post:
        return None

    # 获取更新数据的字典
    update_data = typing_cast(
        dict[str, object], post_update.model_dump(exclude_unset=True)
    )

    # 更新每个字段
    for field, value in update_data.items():
        setattr(db_post, field, value)

    # 单独处理 tags 字段（如果提供）
    if tags is not None:
        db_post.tags = tags

    # 单独处理 publish_date（如果提供）
    if post_update.publish_date is not None:
        db_post.date = post_update.publish_date

    # 提交事务
    await db.commit()

    # 刷新以获取更新后的数据
    await db.refresh(db_post)

    return db_post


async def delete_post(db: AsyncSession, post_id: int) -> bool:
    """
    删除文章及其关联评论、阅读去重记录

    Args:
        db: 数据库会话
        post_id: 要删除的文章 ID

    Returns:
        bool: 删除成功返回 True，文章不存在返回 False
    """
    db_post = await get_post_by_id(db, post_id)
    if not db_post:
        return False

    await db.execute(delete(Comment).where(Comment.post_id == post_id))
    await db.execute(delete(PostViewIP).where(PostViewIP.post_id == post_id))
    await db.execute(delete(PostLike).where(PostLike.post_id == post_id))
    await db.delete(db_post)
    await db.commit()

    return True


async def batch_delete_posts(db: AsyncSession, post_ids: list[int]) -> int:
    """批量删除文章及其关联评论、阅读去重记录"""
    if not post_ids:
        return 0
    await db.execute(delete(Comment).where(Comment.post_id.in_(post_ids)))
    await db.execute(delete(PostViewIP).where(PostViewIP.post_id.in_(post_ids)))
    await db.execute(delete(PostLike).where(PostLike.post_id.in_(post_ids)))
    result = await db.execute(delete(BlogPost).where(BlogPost.id.in_(post_ids)))
    await db.commit()
    return getattr(result, "rowcount", 0) or 0


async def batch_update_post_tags(
    db: AsyncSession, post_ids: list[int], tags: list[str], mode: str = "add"
) -> int:
    """批量为文章追加或替换标签"""
    if not post_ids:
        return 0
    clean_tags = [t.strip() for t in tags if t and t.strip()]
    result = await db.execute(select(BlogPost).where(BlogPost.id.in_(post_ids)))
    posts = list(result.scalars().all())
    for post in posts:
        if mode == "replace":
            post.tags = list(dict.fromkeys(clean_tags))
        else:
            existing = list(post.tags or [])
            post.tags = list(dict.fromkeys(existing + clean_tags))
    await db.commit()
    return len(posts)


async def get_all_posts_for_export(db: AsyncSession) -> list[BlogPost]:
    """获取所有文章（含全文、草稿与定时发布）用于导出备份"""
    result = await db.execute(select(BlogPost).order_by(BlogPost.date.desc()))
    return list(result.scalars().all())


async def get_adjacent_posts(
    db: AsyncSession, current_post: BlogPost
) -> dict[str, BlogPost | None]:
    """获取当前已发布文章的上一篇（更旧）与下一篇（更新）"""
    now = utc_now()
    current_date = current_post.date
    if current_date.tzinfo is None:
        current_date = current_date.replace(tzinfo=timezone.utc)

    base_filter = (
        (BlogPost.status == "published")
        & (BlogPost.date <= now)
        & (BlogPost.id != current_post.id)
    )

    prev_result = await db.execute(
        select(BlogPost)
        .options(defer(BlogPost.content))
        .where(
            base_filter,
            or_(
                BlogPost.date < current_date,
                (BlogPost.date == current_date) & (BlogPost.id < current_post.id),
            ),
        )
        .order_by(BlogPost.date.desc(), BlogPost.id.desc())
        .limit(1)
    )
    next_result = await db.execute(
        select(BlogPost)
        .options(defer(BlogPost.content))
        .where(
            base_filter,
            or_(
                BlogPost.date > current_date,
                (BlogPost.date == current_date) & (BlogPost.id > current_post.id),
            ),
        )
        .order_by(BlogPost.date.asc(), BlogPost.id.asc())
        .limit(1)
    )
    return {
        "prev": prev_result.scalar_one_or_none(),
        "next": next_result.scalar_one_or_none(),
    }


async def search_posts(
    db: AsyncSession,
    query: str,
    skip: int = 0,
    limit: int = 100,
    include_scheduled: bool = False,
) -> list[tuple[BlogPost, float | None]]:
    """
    搜索文章

    在标题、摘要和内容中搜索关键词，PostgreSQL 下按三元组相似度排序。
    默认只返回已发布的文章。

    Args:
        db: 数据库会话
        query: 搜索关键词
        skip: 分页偏移
        limit: 返回数量限制
        include_scheduled: 是否包含定时发布的文章

    Returns:
        list[tuple[BlogPost, float | None]]: (文章, 相似度分数) 列表，非 PostgreSQL 时分数为 None
    """
    now = utc_now()
    bind = db.get_bind()
    is_postgres = bind is not None and bind.dialect.name == "postgresql"

    # 使用 ILIKE 进行大小写不敏感搜索（PostgreSQL 下由 pg_trgm GIN 索引加速）
    search_pattern = f"%{query}%"
    conditions = or_(
        BlogPost.title.ilike(search_pattern),
        BlogPost.content.ilike(search_pattern),
        BlogPost.excerpt.ilike(search_pattern),
    )

    score = None
    if is_postgres:
        # 标题权重最高，摘要次之，正文最低
        score = func.greatest(
            func.similarity(BlogPost.title, query) * 2.0,
            func.similarity(BlogPost.excerpt, query),
            func.similarity(BlogPost.content, query) * 0.5,
        ).label("score")
        sql = select(BlogPost, score).options(defer(BlogPost.content)).where(conditions)
    else:
        sql = select(BlogPost).options(defer(BlogPost.content)).where(conditions)

    # 非管理员模式下，过滤草稿与定时未发布文章
    if not include_scheduled:
        sql = sql.where(BlogPost.status == "published", BlogPost.date <= now)

    if score is not None:
        sql = sql.order_by(score.desc(), BlogPost.date.desc())
        result = await db.execute(sql.offset(skip).limit(limit))
        return [(row[0], row[1]) for row in result.all()]

    result = await db.execute(
        sql.order_by(BlogPost.date.desc()).offset(skip).limit(limit)
    )
    return [(post, None) for post in result.scalars().all()]


# ========== 搜索洞察 ==========


async def log_search(db: AsyncSession, query: str, result_count: int) -> None:
    """记录一次搜索（用于热词与零结果统计）"""
    db.add(SearchLog(query=query, result_count=result_count))
    await db.commit()


async def get_search_stats(db: AsyncSession, days: int = 30) -> dict:
    """统计最近 N 天的搜索热词与零结果词"""
    since = utc_now() - timedelta(days=days)
    query_col = func.lower(SearchLog.query).label("query")

    async def group_queries(extra_conditions: list) -> list[dict]:
        rows = await db.execute(
            select(query_col, func.count().label("count"))
            .where(SearchLog.created_at >= since, *extra_conditions)
            .group_by(query_col)
            .order_by(func.count().desc())
            .limit(10)
        )
        return [{"query": row[0], "count": row[1]} for row in rows.all()]

    total = await db.scalar(
        select(func.count()).select_from(SearchLog).where(SearchLog.created_at >= since)
    )

    return {
        "days": days,
        "total": int(total or 0),
        "top": await group_queries([]),
        "zero_results": await group_queries([SearchLog.result_count == 0]),
    }


# ========== 评论相关 CRUD ==========


async def get_comments_by_post(
    db: AsyncSession, post_id: int, sort: str = "newest"
) -> list[Comment]:
    """获取文章的所有顶级评论

    Args:
        db: 数据库会话
        post_id: 文章 ID
        sort: 排序方式，'newest' 最新优先（默认），'oldest' 最早优先
    """
    # 根据排序方式选择排序方向
    order_func = (
        Comment.created_at.desc() if sort == "newest" else Comment.created_at.asc()
    )

    result = await db.execute(
        select(Comment)
        .where(Comment.post_id == post_id, Comment.parent_id.is_(None))
        .order_by(order_func)
    )
    return list(result.scalars().all())


async def get_comment_replies(db: AsyncSession, parent_id: int) -> list[Comment]:
    """获取评论的所有回复"""
    result = await db.execute(
        select(Comment)
        .where(Comment.parent_id == parent_id)
        .order_by(Comment.created_at.asc())
    )
    return list(result.scalars().all())


async def get_all_post_comments(db: AsyncSession, post_id: int) -> list[Comment]:
    """一次性获取文章下的全部评论（用于内存建树，避免 N+1 查询）"""
    result = await db.execute(
        select(Comment)
        .where(Comment.post_id == post_id)
        .order_by(Comment.created_at.asc())
    )
    return list(result.scalars().all())


async def create_comment(
    db: AsyncSession,
    post_id: int,
    nickname: str,
    content: str,
    parent_id: int | None = None,
) -> Comment:
    """创建匿名评论"""
    db_comment = Comment(
        post_id=post_id, nickname=nickname, content=content, parent_id=parent_id
    )
    db.add(db_comment)
    await db.commit()
    await db.refresh(db_comment)
    return db_comment


async def delete_comment(db: AsyncSession, comment_id: int) -> bool:
    """删除评论及其所有后代回复"""
    db_comment = await db.execute(select(Comment).where(Comment.id == comment_id))
    comment = db_comment.scalar_one_or_none()
    if not comment:
        return False

    # 收集该评论及所有子孙评论 ID
    all_comments_result = await db.execute(
        select(Comment.id, Comment.parent_id).where(Comment.post_id == comment.post_id)
    )
    children_map: dict[int | None, list[int]] = {}
    for cid, pid in all_comments_result.all():
        children_map.setdefault(pid, []).append(cid)

    to_delete: list[int] = []
    stack = [comment_id]
    while stack:
        current = stack.pop()
        to_delete.append(current)
        stack.extend(children_map.get(current, []))

    await db.execute(delete(Comment).where(Comment.id.in_(to_delete)))
    await db.commit()
    return True


# ========== 归档相关 CRUD ==========


async def get_archive_posts_by_year_month(
    db: AsyncSession, year: int, month: int, include_scheduled: bool = False
) -> list[BlogPost]:
    """
    获取指定年月的文章列表

    Args:
        db: 数据库会话
        year: 年份
        month: 月份 (1-12)
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[BlogPost]: 该年月的文章列表
    """
    now = utc_now()

    # 计算该月的起始和结束时间（UTC timezone-aware）
    start_date = datetime(year, month, 1, tzinfo=timezone.utc)
    if month == 12:
        end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end_date = datetime(year, month + 1, 1, tzinfo=timezone.utc)

    sql = (
        select(BlogPost)
        .options(defer(BlogPost.content))
        .where(BlogPost.date >= start_date, BlogPost.date < end_date)
    )

    # 非管理员模式下，过滤草稿与未发布的文章
    if not include_scheduled:
        sql = sql.where(BlogPost.status == "published", BlogPost.date <= now)

    result = await db.execute(sql.order_by(BlogPost.date.desc()))
    return list(result.scalars().all())


async def get_archive_years(
    db: AsyncSession, include_scheduled: bool = False
) -> list[int]:
    """
    获取所有有文章的年份列表

    Args:
        db: 数据库会话
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[int]: 有文章的年份列表（降序）
    """
    now = utc_now()
    query = select(func.extract("YEAR", BlogPost.date).distinct())
    if not include_scheduled:
        query = query.where(BlogPost.status == "published", BlogPost.date <= now)

    result = await db.execute(query.order_by(func.extract("YEAR", BlogPost.date).desc()))
    years = [int(row) for row in result.scalars() if row]
    return years


async def get_archive_by_year(
    db: AsyncSession, year: int, include_scheduled: bool = False
) -> list[BlogPost]:
    """
    获取指定年份的所有文章

    Args:
        db: 数据库会话
        year: 年份
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[BlogPost]: 该年份的文章列表
    """
    now = utc_now()

    start_date = datetime(year, 1, 1, tzinfo=timezone.utc)
    end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)

    sql = (
        select(BlogPost)
        .options(defer(BlogPost.content))
        .where(BlogPost.date >= start_date, BlogPost.date < end_date)
    )

    # 非管理员模式下，过滤未发布的文章
    if not include_scheduled:
        sql = sql.where(BlogPost.status == "published", BlogPost.date <= now)

    result = await db.execute(sql.order_by(BlogPost.date.desc()))
    return list(result.scalars().all())


async def get_post_view_count(db: AsyncSession, post_id: int) -> int:
    """
    获取文章阅读量

    Args:
        db: 数据库会话
        post_id: 文章 ID

    Returns:
        int: 阅读量
    """
    # 直接查询 view_count 字段，避免获取整个文章对象
    result = await db.execute(select(BlogPost.view_count).where(BlogPost.id == post_id))
    return result.scalar_one_or_none() or 0


async def increment_post_view(db: AsyncSession, post_id: int) -> bool:
    """
    增加文章阅读量（原子操作）

    Args:
        db: 数据库会话
        post_id: 文章 ID

    Returns:
        bool: 是否成功增加
    """
    from sqlalchemy import update

    stmt = (
        update(BlogPost)
        .where(BlogPost.id == post_id)
        .values(view_count=BlogPost.view_count + 1)
        .returning(BlogPost.id)
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.scalar_one_or_none() is not None


async def record_post_view(db: AsyncSession, post_id: int, ip: str) -> bool:
    """
    记录文章浏览（同一 IP 24 小时内只计一次）

    Args:
        db: 数据库会话
        post_id: 文章 ID
        ip: 客户端 IP

    Returns:
        bool: 是否成功计数（False 表示已在 24 小时内记录过）
    """
    now = utc_now()
    expired_at = now - timedelta(hours=24)

    result = await db.execute(
        text(
            """
            INSERT INTO post_view_ips (post_id, ip, viewed_at)
            VALUES (:post_id, :ip, :viewed_at)
            ON CONFLICT (post_id, ip)
            DO UPDATE SET viewed_at = EXCLUDED.viewed_at
            WHERE post_view_ips.viewed_at <= :expired_at
            RETURNING id
            """
        ),
        {"post_id": post_id, "ip": ip, "viewed_at": now, "expired_at": expired_at},
    )
    upserted_id = result.scalar_one_or_none()
    if upserted_id is None:
        return False

    _ = await increment_post_view(db, post_id)
    return True


async def get_post_like_count(db: AsyncSession, post_id: int) -> int:
    """获取文章点赞数"""
    result = await db.execute(
        select(func.count()).select_from(PostLike).where(PostLike.post_id == post_id)
    )
    return result.scalar_one() or 0


async def get_post_like_status(db: AsyncSession, post_id: int, ip: str) -> tuple[bool, int]:
    """获取当前 IP 是否已点赞及点赞总数"""
    result = await db.execute(
        select(PostLike.id).where(PostLike.post_id == post_id, PostLike.ip == ip)
    )
    liked = result.scalar_one_or_none() is not None
    return liked, await get_post_like_count(db, post_id)


async def toggle_post_like(db: AsyncSession, post_id: int, ip: str) -> tuple[bool, int]:
    """切换当前 IP 对文章的点赞状态"""
    result = await db.execute(
        select(PostLike).where(PostLike.post_id == post_id, PostLike.ip == ip)
    )
    existing = result.scalar_one_or_none()

    if existing is not None:
        await db.delete(existing)
        liked = False
    else:
        db.add(PostLike(post_id=post_id, ip=ip))
        liked = True

    try:
        await db.commit()
    except IntegrityError:
        # 并发重复点赞时唯一约束生效，回退后仍视为已点赞
        await db.rollback()
        liked = True

    return liked, await get_post_like_count(db, post_id)


async def get_popular_posts(
    db: AsyncSession, limit: int = 5, include_scheduled: bool = False
) -> list[BlogPost]:
    """
    获取热门文章排行

    Args:
        db: 数据库会话
        limit: 返回数量限制
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[BlogPost]: 按热度（阅读量 + 点赞数 × 5）降序排列的文章列表
    """
    now = utc_now()

    # 热度 = 阅读量 + 点赞数 × 5；权重先固定，需要按数据调时再抽到设置
    like_counts = (
        select(PostLike.post_id.label("post_id"), func.count().label("like_count"))
        .group_by(PostLike.post_id)
        .subquery()
    )
    hot_score = BlogPost.view_count + func.coalesce(like_counts.c.like_count, 0) * 5

    sql = (
        select(BlogPost)
        .options(defer(BlogPost.content))
        .outerjoin(like_counts, like_counts.c.post_id == BlogPost.id)
        .order_by(hot_score.desc(), BlogPost.date.desc())
    )

    # 非管理员模式下，过滤草稿与定时未发布文章
    if not include_scheduled:
        sql = sql.where(BlogPost.status == "published", BlogPost.date <= now)

    result = await db.execute(sql.limit(limit))
    return list(result.scalars().all())


async def get_related_posts(
    db: AsyncSession,
    post_id: int,
    tags: list[str],
    limit: int = 5,
    include_scheduled: bool = False,
) -> list[BlogPost]:
    """
    获取相关文章推荐

    基于标签匹配查找相关文章，按匹配数和阅读量排序。

    Args:
        db: 数据库会话
        post_id: 当前文章 ID（排除）
        tags: 当前文章的标签列表
        limit: 返回数量限制
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[BlogPost]: 相关文章列表
    """
    if not tags:
        return []

    now = utc_now()
    target_tags = {str(t).lower() for t in tags[:5]}

    dialect_name = db.bind.dialect.name if db.bind is not None else ""
    query = (
        select(BlogPost)
        .options(defer(BlogPost.content))
        .where(BlogPost.id != post_id)
    )
    if not include_scheduled:
        query = query.where(BlogPost.status == "published", BlogPost.date <= now)

    if dialect_name == "postgresql":
        tag_conditions = [cast(BlogPost.tags, JSONB).contains([tag]) for tag in tags[:5]]
        query = query.where(or_(*tag_conditions)).order_by(BlogPost.view_count.desc())
        result = await db.execute(query)
        candidates = list(result.scalars().all())
    else:
        result = await db.execute(query.order_by(BlogPost.view_count.desc()))
        candidates = [
            p
            for p in result.scalars().all()
            if any(str(t).lower() in target_tags for t in (p.tags or []))
        ]

    if not candidates:
        return []

    # 按标签重合数降序、阅读量降序排序
    candidates.sort(
        key=lambda p: (
            sum(1 for t in (p.tags or []) if str(t).lower() in target_tags),
            p.view_count or 0,
        ),
        reverse=True,
    )
    return candidates[:limit]


async def cleanup_expired_view_records(db: AsyncSession, days: int = 30) -> int:
    """
    清理过期的浏览记录

    Args:
        db: 数据库会话
        days: 保留天数，默认 30 天

    Returns:
        int: 删除的记录数
    """
    result = await db.execute(
        text("""
            DELETE FROM post_view_ips
            WHERE viewed_at < :expired_at
        """),
        {"expired_at": utc_now() - timedelta(days=days)},
    )
    await db.commit()
    # 异步 SQLAlchemy 可能没有 rowcount，使用 safe get
    return getattr(result, "rowcount", 0) or 0


# ========== 管理后台相关 CRUD ==========


async def get_all_comments(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    post_id: int | None = None,
    keyword: str | None = None,
) -> list[Comment]:
    """
    获取所有评论（管理后台使用）

    支持分页、按文章筛选、关键词搜索。

    Args:
        db: 数据库会话
        skip: 跳过的记录数
        limit: 返回数量限制
        post_id: 按文章 ID 筛选（可选）
        keyword: 按昵称或内容搜索（可选）

    Returns:
        List[Comment]: 评论列表
    """
    query = select(Comment).order_by(Comment.created_at.desc())

    if post_id is not None:
        query = query.where(Comment.post_id == post_id)

    if keyword:
        search_pattern = f"%{keyword}%"
        query = query.where(
            or_(
                Comment.nickname.ilike(search_pattern),
                Comment.content.ilike(search_pattern),
            )
        )

    result = await db.execute(query.offset(skip).limit(limit))
    return list(result.scalars().all())


async def get_comments_count(
    db: AsyncSession, post_id: int | None = None, keyword: str | None = None
) -> int:
    """
    获取评论总数（管理后台使用）

    Args:
        db: 数据库会话
        post_id: 按文章 ID 筛选（可选）
        keyword: 按昵称或内容搜索（可选）

    Returns:
        int: 评论总数
    """
    query = select(func.count(Comment.id))

    if post_id is not None:
        query = query.where(Comment.post_id == post_id)

    if keyword:
        search_pattern = f"%{keyword}%"
        query = query.where(
            or_(
                Comment.nickname.ilike(search_pattern),
                Comment.content.ilike(search_pattern),
            )
        )

    result = await db.execute(query)
    return result.scalar() or 0


async def get_dashboard_stats(db: AsyncSession) -> dict[str, int]:
    """
    获取仪表盘统计数据

    Returns:
        dict: 包含文章数、评论数、总阅读量的统计信息
    """
    now = utc_now()

    # 已发布文章总数
    posts_count = await db.execute(
        select(func.count(BlogPost.id)).where(
            BlogPost.status == "published", BlogPost.date <= now
        )
    )
    total_posts = posts_count.scalar() or 0

    # 评论总数
    comments_count = await db.execute(select(func.count(Comment.id)))
    total_comments = comments_count.scalar() or 0

    # 总阅读量
    views_count = await db.execute(select(func.sum(BlogPost.view_count)))
    total_views = views_count.scalar() or 0

    # 定时发布的文章数
    scheduled_count = await db.execute(
        select(func.count(BlogPost.id)).where(
            BlogPost.status == "published", BlogPost.date > now
        )
    )
    scheduled_posts = scheduled_count.scalar() or 0

    # 草稿文章数
    draft_count = await db.execute(
        select(func.count(BlogPost.id)).where(BlogPost.status == "draft")
    )
    draft_posts = draft_count.scalar() or 0

    return {
        "total_posts": total_posts,
        "total_comments": total_comments,
        "total_views": total_views,
        "scheduled_posts": scheduled_posts,
        "draft_posts": draft_posts,
    }


async def get_monthly_posts_stats(
    db: AsyncSession, months: int = 6
) -> list[dict[str, int | str]]:
    """
    获取最近月份的发布文章统计

    Args:
        db: 数据库会话
        months: 返回多少个月的数据

    Returns:
        List[dict]: 每月统计数据 [{month: '2024-01', count: 5}, ...]
    """
    now = utc_now()
    result: list[dict[str, int | str]] = []

    year = now.year
    month = now.month

    for _ in range(months):
        if month == 12:
            end_date = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            end_date = datetime(year, month + 1, 1, tzinfo=timezone.utc)

        start_date = datetime(year, month, 1, tzinfo=timezone.utc)

        count_result = await db.execute(
            select(func.count(BlogPost.id)).where(
                BlogPost.status == "published",
                BlogPost.date >= start_date,
                BlogPost.date < end_date,
            )
        )
        count = count_result.scalar() or 0
        result.append({"month": f"{year}-{month:02d}", "count": count})

        month -= 1
        if month == 0:
            month = 12
            year -= 1

    return list(reversed(result))


# ========== 设置相关 CRUD ==========


async def get_setting(db: AsyncSession, key: str) -> str | None:
    """
    获取设置值

    Args:
        db: 数据库会话
        key: 设置键

    Returns:
        Optional[str]: 设置值，不存在返回 None
    """
    result = await db.execute(select(SiteSettings.value).where(SiteSettings.key == key))
    return result.scalar_one_or_none()


async def get_all_settings(db: AsyncSession) -> list[SiteSettings]:
    """
    获取所有设置

    Args:
        db: 数据库会话

    Returns:
        List[SiteSettings]: 所有设置列表
    """
    result = await db.execute(select(SiteSettings))
    return list(result.scalars().all())


async def set_setting(
    db: AsyncSession, key: str, value: str, description: str | None = None
) -> SiteSettings:
    """
    创建或更新设置

    Args:
        db: 数据库会话
        key: 设置键
        value: 设置值
        description: 设置描述

    Returns:
        SiteSettings: 设置对象
    """
    # 检查是否已存在
    result = await db.execute(select(SiteSettings).where(SiteSettings.key == key))
    existing = result.scalar_one_or_none()

    if existing:
        existing.value = value
        if description:
            existing.description = description
        await db.commit()
        await db.refresh(existing)
        return existing
    else:
        setting = SiteSettings(key=key, value=value, description=description)
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
        return setting


async def delete_setting(db: AsyncSession, key: str) -> bool:
    """
    删除设置

    Args:
        db: 数据库会话
        key: 设置键

    Returns:
        bool: 删除成功返回 True，不存在返回 False
    """
    result = await db.execute(select(SiteSettings).where(SiteSettings.key == key))
    setting = result.scalar_one_or_none()

    if setting:
        await db.delete(setting)
        await db.commit()
        return True
    return False
