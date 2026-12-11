"""
Blog AI 后端 API 主入口文件

本文件是 FastAPI 应用的入口点，定义了：
1. FastAPI 应用实例和全局配置
2. CORS 中间件配置
3. API 路由端点（CRUD 操作）
4. 数据模型转换函数

技术栈：
- FastAPI: Web 框架
- SQLAlchemy: ORM（异步支持）
- Pydantic: 数据验证
"""

# 标准库导入
import io
import json
import logging
import os
import re
import zipfile
from time import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from email.utils import format_datetime
from ipaddress import ip_address, ip_network, AddressValueError
from typing import Any, List
from uuid import uuid4
from xml.sax.saxutils import escape as xml_escape

# 第三方库导入
from fastapi import FastAPI, Depends, HTTPException, status, Request, Query, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

import dotenv

# 加载 .env 环境变量（使用绝对路径确保从任何目录运行都能正确加载）
dotenv.load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

# 内部模块导入
from database import get_db
from models import BlogPost, Comment
from schemas import (
    BlogPostCreate,
    BlogPostUpdate,
    BlogPostResponse,
    BlogPostListItem,
    CommentCreate,
    CommentResponse,
    SearchResult,
    ArchiveGroup,
    ArchiveYear,
    TitleCheckRequest,
    TitleCheckResponse,
    SettingItem,
    SettingUpdate,
    SettingsResponse,
    BatchDeleteRequest,
    BatchTagsRequest,
)

from crud import (
    get_posts,
    get_posts_count as crud_get_posts_count,
    get_all_tags,
    get_post_by_id,
    create_post,
    update_post,
    delete_post,
    batch_delete_posts,
    batch_update_post_tags,
    get_all_posts_for_export,
    get_adjacent_posts,
    search_posts,
    log_search,
    get_search_stats,
    get_comments_by_post,
    get_comment_replies,
    get_all_post_comments,
    create_comment,
    delete_comment,
    get_archive_posts_by_year_month,
    get_archive_years,
    get_archive_by_year,
    record_post_view,
    get_post_like_status,
    toggle_post_like,
    get_popular_posts,
    get_post_view_count,
    check_post_title_exists,
    get_related_posts,
    get_all_comments,
    get_comments_count,
    get_dashboard_stats,
    get_monthly_posts_stats,
    get_setting,
    set_setting,
    get_all_settings,
)

from auth import (
    create_access_token,
    create_admin_token,
    verify_admin_password,
    verify_admin_token,
)
from utils.time import utc_now


# ========== 管理员认证 Pydantic 模型 ==========


class AdminLoginRequest(BaseModel):
    """管理员登录请求"""

    password: str


class AdminLoginResponse(BaseModel):
    """管理员登录响应"""

    success: bool
    message: str
    token: str | None = None


# ========== 滑动窗口频率限制（带过期桶自动清理） ==========

DEFAULT_COMMENT_RATE_LIMIT = 5
DEFAULT_COMMENT_RATE_WINDOW = 60
LOGIN_FAIL_LIMIT = 10
LOGIN_FAIL_WINDOW = 900  # 15 分钟


class SlidingWindowRateLimiter:
    """带过期条目自动淘汰的滑动窗口限流器，防止长期运行内存泄漏"""

    def __init__(self, max_keys: int = 5000) -> None:
        self._buckets: dict[str, list[float]] = {}
        self._max_keys = max_keys
        self._ops = 0

    def _prune(self, key: str, now: float, window: int) -> list[float]:
        timestamps = [t for t in self._buckets.get(key, []) if now - t < window]
        if timestamps:
            self._buckets[key] = timestamps
        else:
            self._buckets.pop(key, None)
        return timestamps

    def _maybe_sweep(self, now: float, window: int) -> None:
        self._ops += 1
        if self._ops < 100 and len(self._buckets) < self._max_keys:
            return
        self._ops = 0
        for k in list(self._buckets.keys()):
            self._prune(k, now, window)
        while len(self._buckets) >= self._max_keys:
            oldest_key = next(iter(self._buckets))
            self._buckets.pop(oldest_key, None)

    def allow(self, key: str, limit: int, window: int) -> bool:
        now = time()
        self._maybe_sweep(now, window)
        timestamps = self._prune(key, now, window)
        if len(timestamps) >= limit:
            return False
        timestamps.append(now)
        self._buckets[key] = timestamps
        return True

    def is_blocked(self, key: str, limit: int, window: int) -> bool:
        now = time()
        timestamps = self._prune(key, now, window)
        return len(timestamps) >= limit

    def record(self, key: str, window: int) -> None:
        now = time()
        self._maybe_sweep(now, window)
        timestamps = self._prune(key, now, window)
        timestamps.append(now)
        self._buckets[key] = timestamps

    def reset(self, key: str) -> None:
        self._buckets.pop(key, None)

    def clear(self) -> None:
        self._buckets.clear()


comment_limiter = SlidingWindowRateLimiter()
login_limiter = SlidingWindowRateLimiter()


def clear_rate_limiters() -> None:
    """供测试清理限流状态"""
    comment_limiter.clear()
    login_limiter.clear()

# 可信代理 IP 列表（从环境变量读取，多个用逗号分隔）
# 仅当请求来自这些 IP 时，才信任 X-Forwarded-For 头
TRUSTED_PROXIES = os.getenv(
    "TRUSTED_PROXIES", "127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
).split(",")


def get_client_ip(request: Request) -> str:
    """
    安全获取客户端真实 IP

    防止 IP 欺骗攻击：
    - 仅信任来自可信代理的 X-Forwarded-For 头
    - 对于来自不可信来源的请求，使用直接连接 IP

    Args:
        request: FastAPI 请求对象

    Returns:
        str: 客户端 IP 地址
    """
    # 获取直接连接 IP
    direct_ip = request.client.host if request.client else None

    # 检查 X-Forwarded-For 头
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded and direct_ip:
        # 提取第一个 IP（原始客户端 IP）
        client_ip = forwarded.split(",")[0].strip()

        # 验证直接连接 IP 是否在可信代理列表中
        try:
            direct_ip_obj = ip_address(direct_ip)
            for proxy in TRUSTED_PROXIES:
                try:
                    # 检查是否是 CIDR 格式
                    if "/" in proxy:
                        if direct_ip_obj in ip_network(proxy, strict=False):
                            return client_ip
                    # 精确匹配
                    elif direct_ip == proxy.strip():
                        return client_ip
                except (AddressValueError, ValueError):
                    # 忽略无效的代理配置
                    continue
        except AddressValueError:
            # 无效的 direct_ip，使用它作为后备
            pass

        # 来自不可信来源，忽略 X-Forwarded-For，使用直接连接 IP
        return direct_ip or client_ip

    return direct_ip or "0.0.0.0"


async def get_comment_rate_config(db: AsyncSession) -> tuple[int, int]:
    """
    获取评论频率限制配置

    优先从设置表读取，读取失败或值非法时回退到默认值。
    """
    limit_value = await get_setting(db, "comment_rate_limit")
    window_value = await get_setting(db, "comment_rate_window")

    def parse_positive_int(value: str | None, default: int) -> int:
        if value is None:
            return default
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default

    rate_limit = parse_positive_int(limit_value, DEFAULT_COMMENT_RATE_LIMIT)
    rate_window = parse_positive_int(window_value, DEFAULT_COMMENT_RATE_WINDOW)
    return rate_limit, rate_window


def check_comment_rate_limit(client_ip: str, rate_limit: int, rate_window: int) -> bool:
    """检查评论频率限制"""
    return comment_limiter.allow(client_ip, rate_limit, rate_window)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期事件处理器

    数据库迁移由 Alembic 管理（migrations/ 目录）
    初始化默认设置
    """
    # 启动时创建数据库表
    import logging

    logger = logging.getLogger(__name__)

    from database import engine
    from models import Base

    # 数据库表创建已禁用，改由 Alembic 迁移管理

    yield


# ========== 管理员认证依赖 ==========

# 使用 auth 模块中的 verify_admin_password 和 create_admin_token


async def get_current_admin(request: Request) -> bool:
    """
    验证管理员身份（JWT 无状态认证）

    从请求头中提取 JWT 令牌并验证。
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要管理员权限",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header.replace("Bearer ", "")

    # 验证 JWT 令牌
    if not verify_admin_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的管理员令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return True


def is_admin_request(request: Request) -> bool:
    """检查请求是否携带有效的管理员 JWT 令牌（不抛出异常）"""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return False
    token = auth_header.replace("Bearer ", "", 1)
    return verify_admin_token(token)


def is_post_scheduled(post: BlogPost) -> bool:
    """判断文章是否未公开（处于草稿状态或定时未到发布时间）"""
    if getattr(post, "status", "published") != "published":
        return True
    post_date = post.date
    if post_date.tzinfo is None:
        post_date = post_date.replace(tzinfo=timezone.utc)
    return post_date > utc_now()


async def verify_include_scheduled_access(
    request: Request, include_scheduled: bool
) -> None:
    if include_scheduled:
        await get_current_admin(request)


# ========== FastAPI 应用初始化 ==========

# 创建 FastAPI 应用实例
app = FastAPI(
    title="Blog AI API",
    description="手绘风格博客后端 API",
    version="1.0.0",
    lifespan=lifespan,
)

# ========== 中间件配置 ==========

# CORS（跨域资源共享）中间件配置
# 从环境变量读取允许的源，多个源用逗号分隔
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

app.add_middleware(GZipMiddleware, minimum_size=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "Origin",
        "X-Requested-With",
    ],
)


# ========== 管理员认证路由 ==========


@app.post("/api/admin/login", response_model=AdminLoginResponse)
async def admin_login(request_body: AdminLoginRequest, request: Request):
    """
    管理员登录（带 IP 失败次数防爆破保护）
    """
    client_ip = get_client_ip(request)
    if login_limiter.is_blocked(client_ip, LOGIN_FAIL_LIMIT, LOGIN_FAIL_WINDOW):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="登录尝试过于频繁，请 15 分钟后再试",
        )

    password = request_body.password

    if not password:
        return AdminLoginResponse(success=False, message="请输入密码", token=None)

    if verify_admin_password(password):
        login_limiter.reset(client_ip)
        token = create_admin_token()
        return AdminLoginResponse(success=True, message="登录成功", token=token)
    else:
        login_limiter.record(client_ip, LOGIN_FAIL_WINDOW)
        return AdminLoginResponse(success=False, message="密码错误", token=None)


@app.post("/api/admin/logout")
async def admin_logout():
    """
    管理员登出

    JWT 是无状态的，登出由客户端移除 token。
    """
    return {"message": "已登出"}


# ========== 工具函数 ==========


# 月份名称映射
MONTH_NAMES = {
    1: "一月",
    2: "二月",
    3: "三月",
    4: "四月",
    5: "五月",
    6: "六月",
    7: "七月",
    8: "八月",
    9: "九月",
    10: "十月",
    11: "十一月",
    12: "十二月",
}


def parse_post_tags(post: BlogPost) -> List[str]:
    """解析文章的 tags 字段，处理 JSON 字符串和列表两种格式"""
    tags = post.tags if post.tags else []
    if isinstance(tags, str):
        try:
            tags = json.loads(tags)
        except (json.JSONDecodeError, TypeError):
            tags = []
    return tags if isinstance(tags, list) else []


# ========== 公开读接口轻量内存缓存 ==========

PUBLIC_CACHE_TTL = 30.0
_public_cache: dict[str, tuple[float, Any]] = {}


def get_cached(key: str) -> Any | None:
    entry = _public_cache.get(key)
    if not entry:
        return None
    expires_at, value = entry
    if time() > expires_at:
        _public_cache.pop(key, None)
        return None
    return value


def set_cached(key: str, value: Any, ttl: float = PUBLIC_CACHE_TTL) -> None:
    _public_cache[key] = (time() + ttl, value)


def invalidate_public_cache() -> None:
    _public_cache.clear()


def post_to_dict(post: BlogPost) -> dict[str, Any]:
    """将 BlogPost ORM 模型转换为完整字典"""
    now = utc_now()
    post_date = post.date
    # 确保两边时区一致
    if post_date.tzinfo is None:
        post_date = post_date.replace(tzinfo=timezone.utc)
    return {
        "id": post.id,
        "title": post.title,
        "excerpt": post.excerpt,
        "content": post.content,
        "date": post.date,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
        "tags": parse_post_tags(post),
        "view_count": post.view_count,
        "status": getattr(post, "status", "published"),
        "is_scheduled": post_date > now,  # 是否定时发布（未来时间）
    }


def post_to_summary_dict(post: BlogPost) -> dict[str, Any]:
    """将 BlogPost ORM 模型转换为列表摘要字典（不传输大字段 content）"""
    now = utc_now()
    post_date = post.date
    if post_date.tzinfo is None:
        post_date = post_date.replace(tzinfo=timezone.utc)
    return {
        "id": post.id,
        "title": post.title,
        "excerpt": post.excerpt,
        "date": post.date,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
        "tags": parse_post_tags(post),
        "view_count": post.view_count,
        "status": getattr(post, "status", "published"),
        "is_scheduled": post_date > now,
    }


def post_to_list_item(post: BlogPost) -> BlogPostListItem:
    """将 BlogPost ORM 模型转换为列表项"""
    return BlogPostListItem(
        id=post.id,
        title=post.title,
        excerpt=post.excerpt,
        date=post.date,
        tags=parse_post_tags(post),
        view_count=post.view_count,
        status=getattr(post, "status", "published"),
    )


def comment_to_dict(comment: Comment, nickname: str | None = None) -> dict[str, Any]:
    """将 Comment ORM 模型转换为字典（匿名评论使用 nickname）"""
    return {
        "id": comment.id,
        "post_id": comment.post_id,
        "nickname": nickname or "匿名用户",
        "content": comment.content,
        "parent_id": comment.parent_id,
        "created_at": comment.created_at,
        "updated_at": comment.updated_at,
    }


def group_posts_by_month(posts: List[BlogPost], year: int) -> List[ArchiveGroup]:
    """将文章列表按月份分组"""
    months_data: dict[int, list[BlogPostListItem]] = {}

    for post in posts:
        post_date = post.date
        if isinstance(post_date, datetime):
            month = post_date.month
        else:
            try:
                month = datetime.fromisoformat(str(post_date)).month
            except ValueError:
                continue

        if month not in months_data:
            months_data[month] = []
        months_data[month].append(post_to_list_item(post))

    months = []
    for month, posts_list in months_data.items():
        months.append(
            ArchiveGroup(
                year=year,
                month=month,
                month_name=MONTH_NAMES.get(month, str(month)),
                post_count=len(posts_list),
                posts=posts_list,
            )
        )

    # 按月份降序排序
    months.sort(key=lambda x: x.month, reverse=True)
    return months


# ========== API 路由 ==========


# ========== 文章搜索路由 ==========


@app.get("/api/search", response_model=List[SearchResult])
async def search_articles(
    request: Request,
    q: str,
    skip: int = 0,
    limit: int = 50,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """
    搜索文章

    Query Parameters:
        q: 搜索关键词
        skip: 分页偏移
        limit: 返回数量限制
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[SearchResult]: 搜索结果列表
    """
    await verify_include_scheduled_access(request, include_scheduled)

    posts = await search_posts(
        db, query=q, skip=skip, limit=limit, include_scheduled=include_scheduled
    )
    # 只记录首屏搜索，写入失败不影响搜索结果
    if q.strip() and skip == 0:
        try:
            await log_search(db, q.strip()[:200], len(posts))
        except Exception:
            await db.rollback()
    return [{**post_to_summary_dict(p), "score": score} for p, score in posts]


# ========== 评论路由 ==========

# 评论回复最大递归深度，防止无限递归
MAX_REPLY_DEPTH = 3


@app.get("/api/posts/{post_id}/comments")
async def get_comments(
    post_id: int,
    request: Request,
    sort: str = Query(default="newest", pattern="^(newest|oldest)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    获取文章的评论列表（单次查询并在内存中构建回复树）

    Path Parameters:
        post_id: 文章 ID

    Query Parameters:
        sort: 排序方式，'newest' 最新优先（默认），'oldest' 最早优先

    Returns:
        List[dict]: 评论列表（包含嵌套回复）
    """
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    all_comments = await get_all_post_comments(db, post_id)

    children_map: dict[int | None, list[Comment]] = defaultdict(list)
    for comment in all_comments:
        children_map[comment.parent_id].append(comment)

    def build_tree(parent_id: int, depth: int = 0) -> list[dict[str, Any]]:
        if depth >= MAX_REPLY_DEPTH:
            return []
        replies = children_map.get(parent_id, [])
        reply_list = []
        for reply in replies:
            reply_dict = comment_to_dict(reply, reply.nickname)
            reply_dict["replies"] = build_tree(reply.id, depth + 1)
            reply_list.append(reply_dict)
        return reply_list

    top_level = list(children_map.get(None, []))
    if sort == "newest":
        top_level.sort(key=lambda c: c.created_at, reverse=True)

    result = []
    for comment in top_level:
        comment_dict = comment_to_dict(comment, comment.nickname)
        comment_dict["replies"] = build_tree(comment.id)
        result.append(comment_dict)

    return result


@app.post(
    "/api/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED
)
async def create_comment_route(
    comment_data: CommentCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    创建匿名评论

    Request Body:
        post_id: 文章 ID
        nickname: 昵称
        content: 评论内容
        parent_id: 父评论 ID（可选，用于回复）

    Returns:
        CommentResponse: 创建的评论

    无需登录，任何人都可以发表评论
    """
    # 检查全局评论开关
    comment_enabled = await get_setting(db, "comment_enabled")
    if comment_enabled is not None and comment_enabled.lower() == "false":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="站点评论功能已关闭",
        )

    # 安全获取客户端 IP
    client_ip = get_client_ip(request)

    # 检查频率限制
    rate_limit, rate_window = await get_comment_rate_config(db)
    if not check_comment_rate_limit(client_ip, rate_limit, rate_window):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="评论过于频繁，请稍后再试",
        )

    # 验证文章是否存在且已发布（管理员除外）
    post = await get_post_by_id(db, comment_data.post_id)
    if not post or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    # 验证父评论是否存在且属于当前文章（如果提供了 parent_id）
    if comment_data.parent_id is not None:
        parent_result = await db.execute(
            select(Comment).where(Comment.id == comment_data.parent_id)
        )
        parent_comment = parent_result.scalar_one_or_none()
        if not parent_comment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="父评论不存在"
            )
        if parent_comment.post_id != comment_data.post_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="父评论不属于当前文章"
            )

    comment = await create_comment(
        db,
        post_id=comment_data.post_id,
        nickname=comment_data.nickname,
        content=comment_data.content,
        parent_id=comment_data.parent_id,
    )

    return comment_to_dict(comment, comment.nickname)


@app.delete("/api/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment_route(
    comment_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    删除评论（仅管理员可操作，会级联删除所有子回复）

    Path Parameters:
        comment_id: 评论 ID

    Returns:
        None: 204 状态码无响应体

    Requires Admin Authentication
    """
    await get_current_admin(request)

    deleted = await delete_comment(db, comment_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="评论不存在")


# ========== 文章路由 ==========


@app.get("/api/tags")
async def list_tags(response: Response, db: AsyncSession = Depends(get_db)):
    """获取所有已发布文章的标签及文章数"""
    response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
    cached = get_cached("tags")
    if cached is not None:
        return cached
    tags = await get_all_tags(db)
    set_cached("tags", tags)
    return tags


@app.get("/api/posts/count")
async def get_posts_count(
    request: Request,
    response: Response,
    include_scheduled: bool = False,
    tag: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    获取文章总数（支持按标签筛选）

    Returns:
        dict: 文章总数
    """
    await verify_include_scheduled_access(request, include_scheduled)
    if not include_scheduled:
        response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
        cache_key = f"posts_count:{tag or ''}"
        cached = get_cached(cache_key)
        if cached is not None:
            return cached

    count = await crud_get_posts_count(
        db, include_scheduled=include_scheduled, tag=tag
    )
    payload = {"count": count}
    if not include_scheduled:
        set_cached(f"posts_count:{tag or ''}", payload)
    return payload


@app.get("/api/posts")
async def list_posts(
    request: Request,
    response: Response,
    skip: int = 0,
    limit: int = 100,
    include_scheduled: bool = False,
    tag: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    获取文章列表（列表不返回全文 content 以提升传输速度）
    """
    await verify_include_scheduled_access(request, include_scheduled)
    if not include_scheduled:
        response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
        cache_key = f"posts:{skip}:{limit}:{tag or ''}"
        cached = get_cached(cache_key)
        if cached is not None:
            return cached

    posts = await get_posts(
        db, skip=skip, limit=limit, include_scheduled=include_scheduled, tag=tag
    )
    payload = [post_to_summary_dict(p) for p in posts]
    if not include_scheduled:
        set_cached(f"posts:{skip}:{limit}:{tag or ''}", payload)
    return payload


@app.get("/api/posts/popular")
async def get_popular_posts_route(
    request: Request,
    response: Response,
    limit: int = 5,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """
    获取热门文章排行
    """
    await verify_include_scheduled_access(request, include_scheduled)
    if not include_scheduled:
        response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
        cache_key = f"popular:{limit}"
        cached = get_cached(cache_key)
        if cached is not None:
            return cached

    posts = await get_popular_posts(
        db, limit=limit, include_scheduled=include_scheduled
    )
    payload = [post_to_list_item(p) for p in posts]
    if not include_scheduled:
        set_cached(f"popular:{limit}", payload)
    return payload


@app.get("/api/posts/{post_id}")
async def get_post(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    获取单篇文章详情（未到发布时间的定时文章仅管理员可见）

    Path Parameters:
        post_id: 文章 ID

    Returns:
        dict: 文章详情

    Raises:
        HTTPException: 404 - 文章不存在
    """
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    return post_to_dict(post)


@app.get("/api/posts/{post_id}/adjacent")
async def get_adjacent_posts_route(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """获取当前文章的上一篇与下一篇导航"""
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    adj = await get_adjacent_posts(db, post)

    def _brief(item: BlogPost | None) -> dict[str, Any] | None:
        if not item:
            return None
        return {"id": item.id, "title": item.title, "date": item.date}

    return {"prev": _brief(adj["prev"]), "next": _brief(adj["next"])}


@app.get("/api/posts/{post_id}/related")
async def get_related_posts_route(
    request: Request,
    post_id: int,
    limit: int = 5,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """获取相关文章推荐"""
    try:
        post = await get_post_by_id(db, post_id)
        if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在"
            )

        # 安全获取 tags
        tags = parse_post_tags(post)
        if not tags:
            return []

        await verify_include_scheduled_access(request, include_scheduled)

        related = await get_related_posts(db, post_id, tags, limit, include_scheduled)

        # 直接返回 BlogPost 对象的字典形式
        return [
            {
                "id": p.id,
                "title": p.title,
                "excerpt": p.excerpt,
                "date": p.date,
                "tags": parse_post_tags(p),
                "view_count": p.view_count,
            }
            for p in related
        ]
    except HTTPException:
        raise
    except Exception as e:
        # 记录详细错误到日志，但不暴露给客户端
        logging.error(
            f"Error fetching related posts for post_id={post_id}: {e}", exc_info=True
        )
        raise HTTPException(status_code=500, detail="获取相关文章失败，请稍后重试")


@app.post("/api/posts/{post_id}/view")
async def record_post_view_route(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    记录文章浏览（同一 IP 24 小时内只计一次）

    Path Parameters:
        post_id: 文章 ID

    Returns:
        dict: 是否成功计数及当前阅读量
    """
    # 验证文章是否存在且已发布（管理员除外）
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    # 检查全局评论开关
    comment_enabled = await get_setting(db, "comment_enabled")
    if comment_enabled is not None and comment_enabled.lower() == "false":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="站点评论功能已关闭",
        )

    # 安全获取客户端 IP
    client_ip = get_client_ip(request)

    # 记录浏览
    counted = await record_post_view(db, post_id, client_ip)
    if counted:
        invalidate_public_cache()

    # 返回当前阅读量
    current_count = await get_post_view_count(db, post_id)

    return {"counted": counted, "view_count": current_count}


@app.get("/api/posts/{post_id}/likes")
async def get_post_likes_route(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """获取文章点赞数及当前 IP 的点赞状态"""
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    liked, count = await get_post_like_status(db, post_id, get_client_ip(request))
    return {"liked": liked, "count": count}


@app.post("/api/posts/{post_id}/like")
async def toggle_post_like_route(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """点赞/取消点赞（同一 IP 只保留一次）"""
    post = await get_post_by_id(db, post_id)
    if post is None or (is_post_scheduled(post) and not is_admin_request(request)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    liked, count = await toggle_post_like(db, post_id, get_client_ip(request))
    return {"liked": liked, "count": count}


@app.post("/api/posts/check-title")
async def check_post_title(
    request_body: TitleCheckRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    检查文章标题是否已存在

    用于创建或编辑文章时的实时验证。

    Request Body:
        TitleCheckRequest: 包含 title 和可选的 exclude_id

    Returns:
        TitleCheckResponse: 标题是否存在及提示信息

    Requires Admin Authentication
    """
    await get_current_admin(request)

    try:
        exists = await check_post_title_exists(
            db, request_body.title, request_body.exclude_id
        )

        if exists:
            return TitleCheckResponse(
                exists=True,
                message=f"标题「{request_body.title}」已存在，请使用其他标题",
            )
        else:
            return TitleCheckResponse(exists=False, message="标题可以使用")
    except Exception:
        # 移除详细错误信息，防止敏感信息泄露
        return TitleCheckResponse(exists=False, message="检查失败，请稍后重试")


@app.post("/api/posts", status_code=status.HTTP_201_CREATED)
async def create_new_post(
    post: BlogPostCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    创建新文章

    Request Body:
        BlogPostCreate: 包含 title, excerpt, content, tags

    Returns:
        dict: 创建的文章详情

    Status Code:
        201: 资源创建成功

    Requires Admin Authentication
    """
    await get_current_admin(request)

    created_post = await create_post(db, post, tags=post.tags)
    invalidate_public_cache()
    return post_to_dict(created_post)


@app.put("/api/posts/{post_id}")
async def update_existing_post(
    post_id: int,
    post_update: BlogPostUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    更新文章

    Path Parameters:
        post_id: 要更新的文章 ID

    Request Body:
        BlogPostUpdate: 要更新的字段（支持部分更新）

    Returns:
        dict: 更新后的文章详情

    Raises:
        HTTPException: 404 - 文章不存在

    Requires Admin Authentication
    """
    await get_current_admin(request)

    # 提取 tags（如果存在）
    tags = (
        post_update.tags
        if hasattr(post_update, "tags") and post_update.tags is not None
        else None
    )

    # 创建不包含 tags 的更新数据
    # BlogPostUpdate 包含 tags，但 BlogPost 模型不需要单独处理
    update_data = post_update.model_dump(exclude_unset=True)
    if "tags" in update_data:
        update_data.pop("tags")

    # 执行更新
    post = await update_post(db, post_id, BlogPostUpdate(**update_data), tags=tags)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    invalidate_public_cache()
    return post_to_dict(post)


@app.delete("/api/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_existing_post(
    post_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    删除文章

    Path Parameters:
        post_id: 要删除的文章 ID

    Returns:
        None: 204 状态码无响应体

    Raises:
        HTTPException: 404 - 文章不存在

    Requires Admin Authentication
    """
    await get_current_admin(request)

    success = await delete_post(db, post_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    invalidate_public_cache()


@app.post("/api/admin/posts/batch-delete")
async def batch_delete_posts_route(
    payload: BatchDeleteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """批量删除文章（仅管理员）"""
    await get_current_admin(request)
    deleted_count = await batch_delete_posts(db, payload.ids)
    invalidate_public_cache()
    return {"deleted": deleted_count}


@app.post("/api/admin/posts/batch-tags")
async def batch_tags_posts_route(
    payload: BatchTagsRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """批量更新文章标签（仅管理员）"""
    await get_current_admin(request)
    updated_count = await batch_update_post_tags(
        db, payload.ids, payload.tags, mode=payload.mode
    )
    invalidate_public_cache()
    return {"updated": updated_count}


@app.get("/api/admin/export")
async def export_posts_markdown_zip(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """导出全部文章为含 Frontmatter 的 Markdown ZIP 压缩包（仅管理员）"""
    await get_current_admin(request)
    posts = await get_all_posts_for_export(db)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for post in posts:
            safe_slug = re.sub(r'[\\/:*?"<>|\s]+', "-", post.title).strip("-") or f"post-{post.id}"
            filename = f"{post.id}-{safe_slug[:60]}.md"
            tags_yaml = json.dumps(parse_post_tags(post), ensure_ascii=False)
            date_iso = post.date.isoformat() if post.date else ""
            frontmatter = (
                f"---\n"
                f"id: {post.id}\n"
                f"title: {json.dumps(post.title, ensure_ascii=False)}\n"
                f"excerpt: {json.dumps(post.excerpt, ensure_ascii=False)}\n"
                f"tags: {tags_yaml}\n"
                f"status: {getattr(post, 'status', 'published')}\n"
                f"date: {date_iso}\n"
                f"---\n\n"
            )
            zf.writestr(filename, frontmatter + (post.content or ""))

    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="blog-posts-backup.zip"'},
    )


# ========== 归档路由 ==========


@app.get("/api/archive", response_model=List[ArchiveYear])
async def get_archive_list(
    request: Request,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """
    获取文章归档列表

    按年份和月份分组返回所有已发布文章

    Query Parameters:
        include_scheduled: 是否包含定时发布的文章

    Returns:
        List[ArchiveYear]: 年度归档列表
    """
    await verify_include_scheduled_access(request, include_scheduled)

    years = await get_archive_years(db, include_scheduled=include_scheduled)
    result = []

    for year in years:
        posts = await get_archive_by_year(db, year, include_scheduled)
        months = group_posts_by_month(posts, year)
        result.append(ArchiveYear(year=year, post_count=len(posts), months=months))

    return result


@app.get("/api/archive/{year}", response_model=ArchiveYear)
async def get_archive_by_year_route(
    request: Request,
    year: int,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """
    获取指定年份的文章归档

    Path Parameters:
        year: 年份

    Query Parameters:
        include_scheduled: 是否包含定时发布的文章

    Returns:
        ArchiveYear: 年度归档信息
    """
    await verify_include_scheduled_access(request, include_scheduled)

    posts = await get_archive_by_year(db, year, include_scheduled)

    if not posts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="该年份没有文章"
        )

    months = group_posts_by_month(posts, year)
    return ArchiveYear(year=year, post_count=len(posts), months=months)


@app.get("/api/archive/{year}/{month}", response_model=ArchiveGroup)
async def get_archive_by_year_month_route(
    request: Request,
    year: int,
    month: int,
    include_scheduled: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """
    获取指定年月的文章归档

    Path Parameters:
        year: 年份
        month: 月份 (1-12)

    Query Parameters:
        include_scheduled: 是否包含定时发布的文章

    Returns:
        ArchiveGroup: 月度归档信息
    """
    if month < 1 or month > 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="月份必须在 1-12 之间"
        )

    await verify_include_scheduled_access(request, include_scheduled)

    posts = await get_archive_posts_by_year_month(db, year, month, include_scheduled)

    if not posts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"{year}年{month}月没有文章"
        )

    return ArchiveGroup(
        year=year,
        month=month,
        month_name=MONTH_NAMES.get(month, str(month)),
        post_count=len(posts),
        posts=[post_to_list_item(p) for p in posts],
    )


# ========== 管理后台路由 ==========


@app.get("/api/admin/stats")
async def get_admin_stats(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    获取仪表盘统计数据

    Returns:
        dict: 包含文章数、评论数、总阅读量、定时文章数的统计信息

    Requires Admin Authentication
    """
    await get_current_admin(request)

    stats = await get_dashboard_stats(db)
    monthly_posts = await get_monthly_posts_stats(db, months=6)

    return {**stats, "monthly_posts": monthly_posts}


@app.get("/api/admin/search-stats")
async def get_admin_search_stats(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """搜索洞察：最近 N 天的热词与零结果词

    Requires Admin Authentication
    """
    await get_current_admin(request)
    return await get_search_stats(db, days=days)


@app.get("/api/admin/comments")
async def get_admin_comments(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    post_id: int | None = Query(None, ge=1),
    keyword: str | None = Query(None, max_length=100),
    db: AsyncSession = Depends(get_db),
):
    """
    获取所有评论（管理后台）

    Query Parameters:
        skip: 跳过的记录数
        limit: 返回数量限制
        post_id: 按文章 ID 筛选
        keyword: 按昵称或内容搜索

    Returns:
        list: 评论列表（含文章标题信息）

    Requires Admin Authentication
    """
    await get_current_admin(request)

    comments = await get_all_comments(
        db, skip=skip, limit=limit, post_id=post_id, keyword=keyword
    )
    total = await get_comments_count(db, post_id=post_id, keyword=keyword)

    # 优化：一次性查询所有需要的文章，避免 N+1 查询问题
    post_ids = list(set(comment.post_id for comment in comments))
    posts_map: dict[int, str] = {}
    if post_ids:
        posts_result = await db.execute(
            select(BlogPost.id, BlogPost.title).where(BlogPost.id.in_(post_ids))
        )
        posts_map = {pid: title for pid, title in posts_result.all()}

    # 构建结果
    result = []
    for comment in comments:
        result.append(
            {
                "id": comment.id,
                "post_id": comment.post_id,
                "post_title": posts_map.get(comment.post_id, "Unknown"),
                "nickname": comment.nickname,
                "content": comment.content,
                "parent_id": comment.parent_id,
                "created_at": comment.created_at,
                "updated_at": comment.updated_at,
            }
        )

    return {"comments": result, "total": total, "skip": skip, "limit": limit}


# ========== 设置路由 ==========

# 允许的设置键白名单
ALLOWED_SETTINGS_KEYS = {
    "comment_rate_limit",
    "comment_rate_window",
    "jwt_expire_minutes",
    "site_title",
    "site_subtitle",
    "site_description",
    "site_keywords",
    "site_notice",
    "author_name",
    "author_bio",
    "github_url",
    "author_email",
    "comment_enabled",
    "posts_per_page",
    "analytics_id",
}

PUBLIC_SETTINGS_DEFAULTS: dict[str, str] = {
    "site_title": "手绘博客",
    "site_subtitle": "记录想法，分享技术，热爱生活",
    "site_description": "记录想法，分享技术，热爱生活",
    "site_notice": "欢迎来到我的手绘博客！这里记录了我的学习笔记和生活感悟。如果有任何问题，欢迎留言交流。",
    "author_name": "博主大大",
    "author_bio": "热爱编程，专注于AI全栈开发",
    "github_url": "https://github.com/kaliluying",
    "author_email": "kaliluying@gmail.com",
    "comment_enabled": "true",
    "posts_per_page": "10",
}


@app.get("/api/settings/public")
async def get_public_settings(response: Response, db: AsyncSession = Depends(get_db)):
    """获取前台公开站点配置（带缓存）"""
    response.headers["Cache-Control"] = "public, max-age=30, stale-while-revalidate=60"
    cached = get_cached("public_settings")
    if cached is not None:
        return cached

    settings_list = await get_all_settings(db)
    db_map = {s.key: s.value for s in settings_list}
    payload = {
        key: db_map.get(key, default_val)
        for key, default_val in PUBLIC_SETTINGS_DEFAULTS.items()
    }
    set_cached("public_settings", payload)
    return payload


@app.get("/api/admin/settings", response_model=SettingsResponse)
async def get_settings(request: Request, db: AsyncSession = Depends(get_db)):
    """
    获取所有设置

    Returns:
        SettingsResponse: 设置列表

    Requires Admin Authentication
    """
    await get_current_admin(request)

    settings = await get_all_settings(db)
    return {
        "settings": [
            SettingItem(key=s.key, value=s.value, description=s.description)
            for s in settings
        ]
    }


@app.post("/api/admin/settings")
async def update_setting(
    request: Request,
    setting_data: SettingUpdate,
    db: AsyncSession = Depends(get_db),
):
    """
    创建或更新设置

    Request Body:
        key: 设置键（仅允许白名单内的键）
        value: 设置值
        description: 设置描述（可选）

    Returns:
        SettingItem: 更新后的设置

    Requires Admin Authentication
    """
    await get_current_admin(request)

    # 验证设置键是否在白名单中
    if setting_data.key not in ALLOWED_SETTINGS_KEYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不允许的设置键。允许的键: {', '.join(sorted(ALLOWED_SETTINGS_KEYS))}",
        )

    setting = await set_setting(
        db,
        key=setting_data.key,
        value=setting_data.value,
        description=setting_data.description,
    )
    invalidate_public_cache()
    return SettingItem(
        key=setting.key, value=setting.value, description=setting.description
    )


# ========== 图片上传（阿里云 OSS） ==========

OSS_BUCKET = os.getenv("OSS_BUCKET", "gmlblog")
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-cn-hangzhou.aliyuncs.com")
OSS_PUBLIC_BASE = os.getenv("OSS_PUBLIC_BASE", "").rstrip("/")
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
}


def _put_to_oss(key: str, data: bytes, content_type: str) -> str:
    """上传到 OSS 并返回可访问 URL（oss2 为同步库，调用方需放进线程池）"""
    import oss2

    auth = oss2.Auth(os.environ["OSS_ACCESS_KEY_ID"], os.environ["OSS_ACCESS_KEY_SECRET"])
    bucket = oss2.Bucket(auth, f"https://{OSS_ENDPOINT}", OSS_BUCKET)
    bucket.put_object(key, data, headers={"Content-Type": content_type})
    base = OSS_PUBLIC_BASE or f"https://{OSS_BUCKET}.{OSS_ENDPOINT}"
    return f"{base}/{key}"


@app.post("/api/admin/upload-image")
async def upload_image(request: Request, file: UploadFile = File(...)):
    """
    上传文章配图到阿里云 OSS

    Returns:
        {"url": "https://..."}

    Requires Admin Authentication
    """
    await get_current_admin(request)

    ext = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if not ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="仅支持 jpg/png/gif/webp 图片",
        )

    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="图片不能超过 5MB"
        )

    if not os.getenv("OSS_ACCESS_KEY_ID") or not os.getenv("OSS_ACCESS_KEY_SECRET"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="服务端未配置 OSS 凭据（OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET）",
        )

    key = f"img/{datetime.now(timezone.utc):%Y%m}/{uuid4().hex[:12]}.{ext}"
    try:
        url = await run_in_threadpool(_put_to_oss, key, data, file.content_type)
    except Exception as exc:  # noqa: BLE001 - OSS 异常类型不受控，统一转 502
        logging.getLogger(__name__).error("OSS 上传失败: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="图片上传失败，请稍后重试"
        )
    return {"url": url}


# ========== SEO 路由 ==========


def get_site_url() -> str:
    """获取站点对外基础 URL（去除末尾斜杠）"""
    return os.getenv("SITE_URL", "https://blog.gmlhub.top").rstrip("/")


@app.get("/robots.txt", response_class=PlainTextResponse)
async def get_robots_txt():
    """获取 robots.txt"""
    site_url = get_site_url()
    return f"""User-agent: *
Allow: /
Disallow: /admin/
Sitemap: {site_url}/sitemap.xml

Crawl-delay: 1
"""


@app.get("/sitemap.xml", response_class=PlainTextResponse)
async def get_sitemap_xml(db: AsyncSession = Depends(get_db)):
    """获取 sitemap.xml"""
    from models import BlogPost
    from sqlalchemy import select

    now = utc_now()
    query = (
        select(BlogPost.id, BlogPost.date, BlogPost.updated_at)
        .where(BlogPost.status == "published", BlogPost.date <= now)
    )
    result = await db.execute(query.order_by(BlogPost.date.desc()))
    posts = result.all()

    site_url = get_site_url()

    xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'

    # 添加首页
    xml_content += f'  <url>\n    <loc>{site_url}/</loc>\n    <changefreq>daily</changefreq>\n    <priority>1.0</priority>\n  </url>\n'

    for post in posts:
        url = f"{site_url}/article/{post.id}"
        lastmod = None
        if post.updated_at:
            lastmod = post.updated_at.strftime("%Y-%m-%d")
        elif post.date:
            lastmod = post.date.strftime("%Y-%m-%d")

        priority = "0.9" if post.updated_at else "0.7"

        xml_content += f'  <url>\n    <loc>{url}</loc>\n'
        if lastmod:
            xml_content += f'    <lastmod>{lastmod}</lastmod>\n'
        xml_content += '    <changefreq>monthly</changefreq>\n'
        xml_content += f'    <priority>{priority}</priority>\n'
        xml_content += '  </url>\n'

    xml_content += '</urlset>'
    return xml_content


@app.get("/rss.xml")
async def get_rss_xml(response: Response, db: AsyncSession = Depends(get_db)):
    """生成 RSS 2.0 订阅源（最近 20 篇已发布文章）"""
    response.headers["Cache-Control"] = "public, max-age=60"
    now = utc_now()
    site_url = get_site_url()

    settings_list = await get_all_settings(db)
    settings_map = {s.key: s.value for s in settings_list}
    site_title = xml_escape(settings_map.get("site_title", PUBLIC_SETTINGS_DEFAULTS["site_title"]))
    site_desc = xml_escape(settings_map.get("site_description", PUBLIC_SETTINGS_DEFAULTS["site_description"]))

    posts = await get_posts(db, skip=0, limit=20, include_scheduled=False)

    items_xml = []
    for post in posts:
        link = f"{site_url}/article/{post.id}"
        pub_dt = post.date if post.date else now
        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
        pub_rfc = format_datetime(pub_dt)
        items_xml.append(
            f"    <item>\n"
            f"      <title>{xml_escape(post.title)}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid>{link}</guid>\n"
            f"      <pubDate>{pub_rfc}</pubDate>\n"
            f"      <description>{xml_escape(post.excerpt)}</description>\n"
            f"    </item>"
        )

    rss_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        '  <channel>\n'
        f'    <title>{site_title}</title>\n'
        f'    <link>{site_url}/</link>\n'
        f'    <description>{site_desc}</description>\n'
        '    <language>zh-CN</language>\n'
        + ("\n".join(items_xml) + "\n" if items_xml else "")
        + "  </channel>\n</rss>"
    )
    return Response(content=rss_xml, media_type="application/rss+xml; charset=utf-8")


# ========== 应用启动入口 ==========

if __name__ == "__main__":
    import uvicorn

    # 使用 uvicorn ASGI 服务器运行应用
    uvicorn.run(app="main:app", host="0.0.0.0", port=8000, reload=True)
