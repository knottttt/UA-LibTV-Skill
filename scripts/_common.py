"""LibTV OpenAPI 公共模块。"""

import urllib.error
import urllib.request
import json
import os
import sys

# 默认 im 环境
IM_BASE = os.environ.get("OPENAPI_IM_BASE", os.environ.get("IM_BASE_URL", "https://im.liblib.tv"))
CANVAS_API_BASE = os.environ.get("LIBTV_CANVAS_API_BASE", "https://api.liblib.tv")
ACCESS_KEY = os.environ.get("LIBTV_ACCESS_KEY", "")

# 项目画布地址前缀，拼上 projectId 即项目地址
PROJECT_CANVAS_BASE = "https://www.liblib.tv/canvas?projectId="


def build_project_url(project_id: str) -> str:
    """根据 projectId（即 projectUuid）拼接项目画布地址"""
    if not project_id:
        return ""
    return PROJECT_CANVAS_BASE + project_id.strip()

if not ACCESS_KEY:
    print("错误：请设置 LIBTV_ACCESS_KEY 环境变量", file=sys.stderr)
    sys.exit(1)


def _headers(extra_headers=None):
    headers = {
        "Authorization": f"Bearer {ACCESS_KEY}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def request_json(url: str, method: str = "GET", body=None, headers=None, timeout: int = 30) -> dict:
    """发起 JSON 请求并返回完整响应，供验证脚本做原始比对。"""
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body_text = resp.read().decode("utf-8")
            try:
                body_json = json.loads(body_text) if body_text else None
            except json.JSONDecodeError:
                body_json = None
            return {
                "ok": True,
                "status": getattr(resp, "status", 200),
                "url": url,
                "requestHeaders": dict(req.header_items()),
                "responseHeaders": dict(resp.headers.items()),
                "bodyText": body_text,
                "json": body_json,
            }
    except urllib.error.HTTPError as e:
        body_text = e.read().decode("utf-8") if e.fp else ""
        try:
            body_json = json.loads(body_text) if body_text else None
        except json.JSONDecodeError:
            body_json = None
        return {
            "ok": False,
            "status": e.code,
            "url": url,
            "requestHeaders": dict(req.header_items()),
            "responseHeaders": dict(e.headers.items()) if e.headers else {},
            "bodyText": body_text,
            "json": body_json,
            "error": f"HTTPError {e.code}",
        }
    except urllib.error.URLError as e:
        return {
            "ok": False,
            "status": None,
            "url": url,
            "requestHeaders": dict(req.header_items()),
            "responseHeaders": {},
            "bodyText": "",
            "json": None,
            "error": f"URLError: {e.reason}",
        }


def _extract_json_or_exit(result: dict) -> dict:
    if result.get("ok"):
        return result.get("json") or {}

    status = result.get("status")
    body_text = result.get("bodyText", "")
    error = result.get("error", "请求失败")
    if status is not None:
        print(f"API 错误 {status}: {body_text}", file=sys.stderr)
    else:
        print(f"网络错误: {error}", file=sys.stderr)
    sys.exit(1)


def api_post(path: str, body: dict, extra_headers=None) -> dict:
    """POST 请求 agent-im OpenAPI。"""
    url = f"{IM_BASE.rstrip('/')}{path}"
    result = request_json(url, method="POST", body=body, headers=_headers(extra_headers))
    return _extract_json_or_exit(result)


def api_get(path: str, extra_headers=None) -> dict:
    """GET 请求 agent-im OpenAPI。"""
    url = f"{IM_BASE.rstrip('/')}{path}"
    result = request_json(url, method="GET", headers=_headers(extra_headers))
    return _extract_json_or_exit(result)


def canvas_api_post(path: str, body: dict, extra_headers=None) -> dict:
    """POST 请求 Canvas API，返回完整响应供验证使用。"""
    url = f"{CANVAS_API_BASE.rstrip('/')}{path}"
    return request_json(url, method="POST", body=body, headers=_headers(extra_headers))


def create_session(session_id: str = "", message: str = "") -> dict:
    """
    创建会话或向已有会话发消息。
    返回 data: { projectUuid, sessionId }。
    """
    body = {}
    if session_id:
        body["sessionId"] = session_id
    if message:
        body["message"] = message
    resp = api_post("/openapi/session", body)
    return resp.get("data", {})


def query_session(session_id: str, after_seq: int = 0) -> dict:
    """
    查询会话消息列表。
    返回 data: { messages: [...] }。
    """
    path = f"/openapi/session/{session_id}"
    if after_seq > 0:
        path += f"?afterSeq={after_seq}"
    resp = api_get(path)
    return resp.get("data", {})


def change_project() -> dict:
    """
    切换当前 accessKey 绑定的项目（调用 libtv 切换项目，后续 create_session 将使用新项目）。
    返回 data: { projectUuid }。
    """
    resp = api_post("/openapi/session/change-project", {})
    return resp.get("data", {})


def check_sensitive_name(name: str, extra_headers=None) -> dict:
    """
    调用敏感词校验接口。
    当前默认请求体仅发送 content，后续以验证结果为准。
    """
    return canvas_api_post("/api/community/sensitive/filter", {"content": name}, extra_headers=extra_headers)


def update_canvas_project(project_uuid: str, name: str, session_id: str = "", timestamp=None, extra_headers=None) -> dict:
    """
    调用项目改名接口。
    sessionId/timestamp 是否强依赖由验证脚本确认，因此这里只按传入参数原样透传。
    """
    body = {
        "uuid": project_uuid,
        "name": name,
    }
    if session_id:
        body["sessionId"] = session_id
    if timestamp is not None:
        body["timestamp"] = timestamp
    return canvas_api_post("/api/canvas/project/update", body, extra_headers=extra_headers)
