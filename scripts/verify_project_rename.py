#!/usr/bin/env python3
"""验证 Canvas 项目改名依赖：sessionId / timestamp / headers / projectUuid 配对关系。"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from _common import (
    CANVAS_API_BASE,
    IM_BASE,
    build_project_url,
    change_project,
    check_sensitive_name,
    create_session,
    update_canvas_project,
)


def parse_header_items(items):
    headers = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"无效请求头格式: {item}，应为 Key=Value")
        key, value = item.split("=", 1)
        headers[key.strip()] = value.strip()
    return headers


def compact_headers(headers):
    return sorted(list((headers or {}).keys()))


def normalize_response(label, response, request_body, session_source, timestamp_source, notes=None):
    return {
        "case": label,
        "ok": response.get("ok"),
        "status": response.get("status"),
        "url": response.get("url"),
        "requestHeaderNames": compact_headers(response.get("requestHeaders")),
        "requestBody": request_body,
        "responseBody": response.get("bodyText"),
        "sessionIdSource": session_source,
        "timestampSource": timestamp_source,
        "notes": notes or "",
    }


def run_rename_case(label, project_uuid, session_id, name, timestamp, extra_headers, session_source, timestamp_source, notes=""):
    body = {
        "uuid": project_uuid,
        "name": name,
    }
    if session_id:
        body["sessionId"] = session_id
    if timestamp is not None:
        body["timestamp"] = timestamp
    response = update_canvas_project(
        project_uuid=project_uuid,
        name=name,
        session_id=session_id,
        timestamp=timestamp,
        extra_headers=extra_headers,
    )
    return normalize_response(label, response, body, session_source, timestamp_source, notes=notes)


def prepare_fresh_context(message):
    project_data = change_project()
    session_data = create_session(message=message)
    project_uuid = session_data.get("projectUuid", "") or project_data.get("projectUuid", "")
    session_id = session_data.get("sessionId", "")
    return {
        "projectUuid": project_uuid,
        "projectUrl": build_project_url(project_uuid),
        "sessionId": session_id,
        "rawChangeProjectData": project_data,
        "rawCreateSessionData": session_data,
        "message": message,
    }


def main():
    parser = argparse.ArgumentParser(
        description="验证 Canvas 改名接口依赖关系，不接入正式主链路。",
        epilog="""
示例:
  # 1) 用抓包值直调
  python3 verify_project_rename.py ^
    --project-id 5d83d306e7ef42f09ab6ccac7db2b70c ^
    --session-id IKMMX1Tuq3GX5FYPIiaw ^
    --timestamp 1779865827519 ^
    --name "rename-check-captured"

  # 2) 自动切新项目 + 发一条测试消息，再跑依赖验证
  python3 verify_project_rename.py --prepare-current-message "rename verification current"

  # 3) 同时验证错配 sessionId
  python3 verify_project_rename.py ^
    --prepare-current-message "rename verification current" ^
    --prepare-mismatch-message "rename verification mismatch"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--project-id", default="", help="已知 projectUuid，用于抓包值直调")
    parser.add_argument("--session-id", default="", help="已知 sessionId，用于抓包值直调")
    parser.add_argument("--timestamp", type=int, default=None, help="已知 timestamp，用于抓包值直调")
    parser.add_argument("--name", default="rename-verification", help="测试用项目名称")
    parser.add_argument("--prepare-current-message", default="", help="自动执行 change_project + create_session(message)，得到当前项目的新鲜 projectUuid/sessionId")
    parser.add_argument("--prepare-mismatch-message", default="", help="自动执行另一轮 change_project + create_session(message)，得到另一个项目的新鲜 sessionId，专供错配用例")
    parser.add_argument("--skip-dynamic-timestamp", action="store_true", help="跳过 Date.now() 替换验证")
    parser.add_argument("--skip-without-session", action="store_true", help="跳过去掉 sessionId 的验证")
    parser.add_argument("--skip-bearer-only", action="store_true", help="跳过 Bearer-only 认证验证")
    parser.add_argument("--run-sensitive-filter", action="store_true", help="额外验证 sensitive/filter 的最小请求体")
    parser.add_argument("--extra-header", action="append", default=[], help="额外请求头，格式 Key=Value，可重复传入")
    args = parser.parse_args()

    extra_headers = parse_header_items(args.extra_header)
    results = []
    prepared = {}

    if args.project_id or args.session_id or args.timestamp is not None:
        if not (args.project_id and args.session_id and args.timestamp is not None):
            print("错误：抓包值直调模式必须同时提供 --project-id、--session-id、--timestamp", file=sys.stderr)
            sys.exit(1)
        results.append(
            run_rename_case(
                label="captured_values_direct",
                project_uuid=args.project_id,
                session_id=args.session_id,
                name=args.name,
                timestamp=args.timestamp,
                extra_headers=extra_headers,
                session_source="captured_cli",
                timestamp_source="captured_cli",
                notes="使用外部抓包得到的 projectUuid/sessionId/timestamp 直调 project/update",
            )
        )

    current_context = None
    mismatch_context = None

    if args.prepare_mismatch_message and not args.prepare_current_message:
        print("错误：运行错配 sessionId 用例时，必须同时提供 --prepare-current-message", file=sys.stderr)
        sys.exit(1)

    if args.prepare_current_message:
        current_context = prepare_fresh_context(args.prepare_current_message)
        prepared["current"] = current_context
        current_timestamp = args.timestamp if args.timestamp is not None else int(time.time() * 1000)
        current_timestamp_source = "captured_cli" if args.timestamp is not None else "runtime_now"
        results.append(
            run_rename_case(
                label="fresh_current_project",
                project_uuid=current_context["projectUuid"],
                session_id=current_context["sessionId"],
                name=args.name,
                timestamp=current_timestamp,
                extra_headers=extra_headers,
                session_source="create_session_current_project",
                timestamp_source=current_timestamp_source,
                notes="change_project + create_session(message) 后，使用当前项目新鲜返回值改名",
            )
        )

        if not args.skip_dynamic_timestamp:
            results.append(
                run_rename_case(
                    label="fresh_current_project_dynamic_timestamp",
                    project_uuid=current_context["projectUuid"],
                    session_id=current_context["sessionId"],
                    name=f"{args.name}-dynamic",
                    timestamp=int(time.time() * 1000),
                    extra_headers=extra_headers,
                    session_source="create_session_current_project",
                    timestamp_source="runtime_now",
                    notes="显式验证运行时毫秒时间戳是否可用",
                )
            )

        if not args.skip_without_session:
            results.append(
                run_rename_case(
                    label="fresh_current_project_without_session",
                    project_uuid=current_context["projectUuid"],
                    session_id="",
                    name=f"{args.name}-no-session",
                    timestamp=int(time.time() * 1000),
                    extra_headers=extra_headers,
                    session_source="omitted",
                    timestamp_source="runtime_now",
                    notes="去掉 sessionId，验证它是否是硬依赖",
                )
            )

        if not args.skip_bearer_only:
            results.append(
                run_rename_case(
                    label="fresh_current_project_bearer_only",
                    project_uuid=current_context["projectUuid"],
                    session_id=current_context["sessionId"],
                    name=f"{args.name}-bearer-only",
                    timestamp=int(time.time() * 1000),
                    extra_headers={},
                    session_source="create_session_current_project",
                    timestamp_source="runtime_now",
                    notes="不附加任何额外 header，仅保留 Bearer + Content-Type",
                )
            )

    if args.prepare_mismatch_message:
        mismatch_context = prepare_fresh_context(args.prepare_mismatch_message)
        prepared["mismatch"] = mismatch_context
        results.append(
            run_rename_case(
                label="mismatched_session_from_other_project",
                project_uuid=current_context["projectUuid"],
                session_id=mismatch_context["sessionId"],
                name=f"{args.name}-mismatch",
                timestamp=int(time.time() * 1000),
                extra_headers=extra_headers,
                session_source="create_session_other_project",
                timestamp_source="runtime_now",
                notes="使用另一个已知可用项目中新鲜创建出来的 sessionId 去改当前项目名字，验证 sessionId 与 projectUuid 是否必须配对",
            )
        )

    filter_result = None
    if args.run_sensitive_filter:
        filter_name = args.name
        response = check_sensitive_name(filter_name, extra_headers=extra_headers)
        filter_result = normalize_response(
            "sensitive_filter_minimal_body",
            response,
            {"content": filter_name},
            session_source="not_used",
            timestamp_source="not_used",
            notes="当前默认仅发送 content 字段，后续以联调结果为准",
        )

    out = {
        "imBase": IM_BASE,
        "canvasApiBase": CANVAS_API_BASE,
        "preparedContexts": prepared,
        "cases": results,
    }
    if filter_result:
        out["sensitiveFilter"] = filter_result

    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
