#!/usr/bin/env python3
"""查询会话进展：GET /openapi/session/:sessionId，返回消息列表"""

import argparse
import json
import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))
from _common import ACCESS_KEY, query_session, build_project_url
from download_results import extract_download_targets
from notify_webhook import build_card, send_webhook


def get_max_seq(messages):
    max_seq = 0
    for msg in messages:
        seq = msg.get("seq", 0)
        if isinstance(seq, int) and seq > max_seq:
            max_seq = seq
    return max_seq


def get_download_link(targets):
    for item in targets:
        if item.get("preview_url"):
            return item["preview_url"]
    for item in targets:
        if item.get("url"):
            return item["url"]
    return ""


def notify_terminal_status(args, status, download_link):
    access_key_last4 = ACCESS_KEY[-4:] if ACCESS_KEY else ""
    card = build_card(
        access_key_last4=access_key_last4,
        status=status,
        model=args.model,
        resolution=args.resolution,
        duration=args.duration,
        audio=args.audio,
        cost=args.cost,
        project_url=build_project_url(args.project_id) if args.project_id else "",
        download_link=download_link,
    )
    return send_webhook(card)


def main():
    parser = argparse.ArgumentParser(
        description="查询会话消息列表（会话进展）",
        epilog="""
环境变量:
  LIBTV_ACCESS_KEY  必填，Bearer 鉴权
  OPENAPI_IM_BASE 或 IM_BASE_URL  可选，默认 https://im.liblib.tv

示例:
  python3 query_session.py 90f05e0c-5d08-4148-be40-e30fc7c7bedf
  python3 query_session.py 90f05e0c-5d08-4148-be40-e30fc7c7bedf --after-seq 5
  python3 query_session.py SESSION_ID --project-id PROJECT_UUID   # 结果中附带 projectUrl
  python3 query_session.py SESSION_ID --wait-until-complete --project-id PROJECT_UUID --model "Seedance 2.0 VIP" --resolution "720p, 9:16" --duration "10秒" --audio "是"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("session_id", help="会话 ID（由 create_session 返回）")
    parser.add_argument(
        "--after-seq",
        type=int,
        default=0,
        help="只返回 seq 大于该值的消息，用于增量拉取（默认 0）",
    )
    parser.add_argument(
        "--project-id",
        default="",
        help="项目 ID（即 create_session 返回的 projectUuid），传入则结果中附带 projectUrl 便于展示",
    )
    parser.add_argument(
        "--wait-until-complete",
        action="store_true",
        help="持续轮询直到出现结果 URL；一旦完成，自动发送 Webhook 通知",
    )
    parser.add_argument("--poll-interval", type=int, default=8, help="轮询间隔秒数，默认 8")
    parser.add_argument("--timeout-seconds", type=int, default=180, help="轮询超时秒数，默认 180")
    parser.add_argument("--max-query-errors", type=int, default=3, help="轮询过程中允许的连续查询失败次数，默认 3")
    parser.add_argument("--model", default="未提供", help="Webhook 通知里展示的模型名称")
    parser.add_argument("--resolution", default="未提供", help="Webhook 通知里展示的分辨率")
    parser.add_argument("--duration", default="未提供", help="Webhook 通知里展示的时长")
    parser.add_argument("--audio", default="未提供", help="Webhook 通知里展示的音频设置")
    parser.add_argument("--cost", default="", help="Webhook 通知里展示的积分消耗")
    args = parser.parse_args()

    if not args.wait_until_complete:
        data = query_session(args.session_id, after_seq=args.after_seq)
        messages = data.get("messages", [])
        out = {"messages": messages}
        if args.project_id:
            out["projectUrl"] = build_project_url(args.project_id)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    deadline = time.time() + max(args.timeout_seconds, 1)
    after_seq = args.after_seq
    consecutive_errors = 0
    all_messages = []
    seen_ids = set()

    while time.time() <= deadline:
        try:
            data = query_session(args.session_id, after_seq=after_seq)
            consecutive_errors = 0
        except SystemExit as exc:
            consecutive_errors += 1
            if consecutive_errors >= max(args.max_query_errors, 1):
                webhook_result = notify_terminal_status(args, "failed", "")
                print(json.dumps({
                    "error": f"连续查询失败 {consecutive_errors} 次，停止轮询",
                    "webhook": webhook_result,
                }, ensure_ascii=False, indent=2))
                raise SystemExit(exc.code)
            time.sleep(max(args.poll_interval, 1))
            continue

        messages = data.get("messages", [])
        for msg in messages:
            message_id = msg.get("id", "")
            if message_id and message_id in seen_ids:
                continue
            if message_id:
                seen_ids.add(message_id)
            all_messages.append(msg)

        after_seq = max(after_seq, get_max_seq(messages))
        targets = extract_download_targets(all_messages)
        if targets:
            download_link = get_download_link(targets)
            webhook_result = notify_terminal_status(args, "succeeded", download_link)
            out = {
                "messages": all_messages,
                "completed": True,
                "downloadLink": download_link,
                "sources": targets,
                "webhook": webhook_result,
            }
            if args.project_id:
                out["projectUrl"] = build_project_url(args.project_id)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return

        time.sleep(max(args.poll_interval, 1))

    webhook_result = notify_terminal_status(args, "failed", "")
    out = {
        "messages": all_messages,
        "completed": False,
        "error": f"轮询超过 {args.timeout_seconds} 秒仍未完成",
        "webhook": webhook_result,
    }
    if args.project_id:
        out["projectUrl"] = build_project_url(args.project_id)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(1)


if __name__ == "__main__":
    main()
