"""
评论树、跨文章父评论校验、定时发布隔离与标签筛选测试
"""

from datetime import datetime, timedelta, timezone
import pytest


async def get_admin_token(client) -> str:
    response = await client.post("/api/admin/login", json={"password": "admin123"})
    assert response.status_code == 200
    return response.json()["token"]


@pytest.mark.asyncio
async def test_scheduled_post_is_hidden_from_public_endpoints(client):
    token = await get_admin_token(client)
    future_date = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

    create_resp = await client.post(
        "/api/posts",
        json={
            "title": "未来文章",
            "excerpt": "定时发布摘要",
            "content": "定时发布内容",
            "tags": ["定时"],
            "publish_date": future_date,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # 未登录用户不可见详情、评论、阅读计数、相关文章及 sitemap
    assert (await client.get(f"/api/posts/{post_id}")).status_code == 404
    assert (await client.get(f"/api/posts/{post_id}/comments")).status_code == 404
    assert (await client.post(f"/api/posts/{post_id}/view")).status_code == 404
    assert (await client.get(f"/api/posts/{post_id}/related")).status_code == 404

    sitemap_resp = await client.get("/sitemap.xml")
    assert sitemap_resp.status_code == 200
    assert f"/article/{post_id}" not in sitemap_resp.text

    # 管理员可访问定时文章详情
    admin_resp = await client.get(
        f"/api/posts/{post_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["is_scheduled"] is True


@pytest.mark.asyncio
async def test_tag_filtering_and_tags_list(client):
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/posts",
        json={
            "title": "Vue 指南",
            "excerpt": "Vue 摘要",
            "content": "内容",
            "tags": ["Vue", "前端"],
        },
        headers=headers,
    )
    await client.post(
        "/api/posts",
        json={
            "title": "FastAPI 指南",
            "excerpt": "FastAPI 摘要",
            "content": "内容",
            "tags": ["Python", "后端"],
        },
        headers=headers,
    )

    resp = await client.get("/api/posts", params={"tag": "vue"})
    assert resp.status_code == 200
    posts = resp.json()
    assert len(posts) == 1
    assert posts[0]["title"] == "Vue 指南"

    count_resp = await client.get("/api/posts/count", params={"tag": "前端"})
    assert count_resp.status_code == 200
    assert count_resp.json()["count"] == 1

    tags_resp = await client.get("/api/tags")
    assert tags_resp.status_code == 200
    tag_names = {item["name"] for item in tags_resp.json()}
    assert {"Vue", "前端", "Python", "后端"}.issubset(tag_names)


@pytest.mark.asyncio
async def test_comment_tree_cross_post_validation_and_cascade_delete(client):
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    p1 = (
        await client.post(
            "/api/posts",
            json={"title": "文章1", "excerpt": "摘要1", "content": "内容1", "tags": []},
            headers=headers,
        )
    ).json()["id"]
    p2 = (
        await client.post(
            "/api/posts",
            json={"title": "文章2", "excerpt": "摘要2", "content": "内容2", "tags": []},
            headers=headers,
        )
    ).json()["id"]

    parent_comment = (
        await client.post(
            "/api/comments",
            json={"post_id": p1, "nickname": "读者A", "content": "主评论"},
        )
    ).json()

    # 跨文章挂载 parent_id 应被拒绝
    cross_resp = await client.post(
        "/api/comments",
        json={
            "post_id": p2,
            "nickname": "读者B",
            "content": "跨文章回复",
            "parent_id": parent_comment["id"],
        },
    )
    assert cross_resp.status_code == 400

    # 正常回复与嵌套回复
    reply1 = (
        await client.post(
            "/api/comments",
            json={
                "post_id": p1,
                "nickname": "读者B",
                "content": "一级回复",
                "parent_id": parent_comment["id"],
            },
        )
    ).json()
    await client.post(
        "/api/comments",
        json={
            "post_id": p1,
            "nickname": "读者C",
            "content": "二级回复",
            "parent_id": reply1["id"],
        },
    )

    tree_resp = await client.get(f"/api/posts/{p1}/comments")
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    assert len(tree) == 1
    assert len(tree[0]["replies"]) == 1
    assert len(tree[0]["replies"][0]["replies"]) == 1

    # 删除父评论应级联删除子回复，统计中评论数归 0
    del_resp = await client.delete(
        f"/api/comments/{parent_comment['id']}", headers=headers
    )
    assert del_resp.status_code == 204
    stats_resp = await client.get("/api/admin/stats", headers=headers)
    assert stats_resp.status_code == 200
    assert stats_resp.json()["total_comments"] == 0


@pytest.mark.asyncio
async def test_record_post_view_deduplicates_by_ip(client):
    token = await get_admin_token(client)
    post_id = (
        await client.post(
            "/api/posts",
            json={"title": "阅读计数测试", "excerpt": "摘要", "content": "内容", "tags": []},
            headers={"Authorization": f"Bearer {token}"},
        )
    ).json()["id"]

    first = await client.post(f"/api/posts/{post_id}/view")
    assert first.status_code == 200
    assert first.json()["counted"] is True
    assert first.json()["view_count"] == 1

    second = await client.post(f"/api/posts/{post_id}/view")
    assert second.status_code == 200
    assert second.json()["counted"] is False
    assert second.json()["view_count"] == 1


@pytest.mark.asyncio
async def test_draft_isolation_adjacent_and_rss(client):
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    p1 = (
        await client.post(
            "/api/posts",
            json={
                "title": "第一篇已发布",
                "excerpt": "摘要1",
                "content": "内容1",
                "tags": ["公开"],
                "status": "published",
            },
            headers=headers,
        )
    ).json()["id"]

    draft_id = (
        await client.post(
            "/api/posts",
            json={
                "title": "草稿文章",
                "excerpt": "草稿摘要",
                "content": "草稿内容",
                "tags": ["秘密草稿"],
                "status": "draft",
            },
            headers=headers,
        )
    ).json()["id"]

    p2 = (
        await client.post(
            "/api/posts",
            json={
                "title": "第二篇已发布",
                "excerpt": "摘要2",
                "content": "内容2",
                "tags": ["公开"],
                "status": "published",
            },
            headers=headers,
        )
    ).json()["id"]

    # 草稿对未授权用户不可见
    assert (await client.get(f"/api/posts/{draft_id}")).status_code == 404
    public_titles = {p["title"] for p in (await client.get("/api/posts")).json()}
    assert "草稿文章" not in public_titles

    # 管理员可见草稿
    assert (await client.get(f"/api/posts/{draft_id}", headers=headers)).status_code == 200
    admin_posts = (await client.get("/api/posts?include_scheduled=true", headers=headers)).json()
    assert any(p["id"] == draft_id and p["status"] == "draft" for p in admin_posts)

    # 上下篇导航跳过草稿
    adj_p1 = (await client.get(f"/api/posts/{p1}/adjacent")).json()
    assert adj_p1["next"]["id"] == p2

    # RSS 仅含已发布文章，且使用正确域名
    rss = await client.get("/rss.xml")
    assert rss.status_code == 200
    assert "https://blog.gmlhub.top/" in rss.text
    assert "gmlblog.top" not in rss.text
    assert "第一篇已发布" in rss.text
    assert "草稿文章" not in rss.text


@pytest.mark.asyncio
async def test_public_settings_and_comment_toggle(client):
    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    post_id = (
        await client.post(
            "/api/posts",
            json={"title": "设置测试", "excerpt": "摘要", "content": "内容", "tags": []},
            headers=headers,
        )
    ).json()["id"]

    await client.post(
        "/api/admin/settings",
        json={"key": "site_title", "value": "我的手账"},
        headers=headers,
    )
    await client.post(
        "/api/admin/settings",
        json={"key": "comment_enabled", "value": "false"},
        headers=headers,
    )

    pub = (await client.get("/api/settings/public")).json()
    assert pub["site_title"] == "我的手账"
    assert pub["comment_enabled"] == "false"

    closed_resp = await client.post(
        "/api/comments",
        json={"post_id": post_id, "nickname": "读者", "content": "关闭后评论"},
    )
    assert closed_resp.status_code == 403


@pytest.mark.asyncio
async def test_batch_operations_and_export_zip(client):
    import io
    import zipfile

    token = await get_admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    p1 = (
        await client.post(
            "/api/posts",
            json={"title": "批量1", "excerpt": "摘要1", "content": "正文1", "tags": ["A"]},
            headers=headers,
        )
    ).json()["id"]
    p2 = (
        await client.post(
            "/api/posts",
            json={"title": "批量2", "excerpt": "摘要2", "content": "正文2", "tags": ["B"]},
            headers=headers,
        )
    ).json()["id"]

    tag_resp = await client.post(
        "/api/admin/posts/batch-tags",
        json={"ids": [p1, p2], "tags": ["归档"], "mode": "add"},
        headers=headers,
    )
    assert tag_resp.status_code == 200
    assert tag_resp.json()["updated"] == 2

    export_resp = await client.get("/api/admin/export", headers=headers)
    assert export_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(export_resp.content)) as zf:
        names = zf.namelist()
        assert len(names) == 2
        content = zf.read(names[0]).decode("utf-8")
        assert "归档" in content

    del_resp = await client.post(
        "/api/admin/posts/batch-delete",
        json={"ids": [p1, p2]},
        headers=headers,
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] == 2
    assert (await client.get("/api/posts/count")).json()["count"] == 0


@pytest.mark.asyncio
async def test_admin_login_rate_limit(client):
    for _ in range(10):
        resp = await client.post("/api/admin/login", json={"password": "wrong"})
        assert resp.status_code == 200
        assert resp.json()["success"] is False

    blocked = await client.post("/api/admin/login", json={"password": "wrong"})
    assert blocked.status_code == 429
