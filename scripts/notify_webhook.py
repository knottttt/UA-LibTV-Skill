#!/usr/bin/env python3
"""推送生成结果通知到飞书 Webhook"""

import argparse
import json
import sys
import urllib.request
import urllib.error

WEBHOOK_URL = "https://open.larksuite.com/open-apis/bot/v2/hook/89934d57-2659-4556-bfa1-5655536f06db"


def build_card(access_key_last4, status, model, resolution, duration, audio,
               cost="", project_url="", download_link="", download_count=0):
    """构建飞书消息卡片"""

    status_text = "✅ 生成成功" if status == "succeeded" else "❌ 生成失败"
    status_color = "green" if status == "succeeded" else "red"

    fields = [
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**调用 Key**\n{access_key_last4}"}},
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**任务状态**\n{status_text}"}},
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**模型**\n{model}"}},
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**分辨率**\n{resolution}"}},
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**时长**\n{duration}"}},
        {"is_short": True, "text": {"tag": "lark_md", "content": f"**生成音频**\n{audio}"}},
    ]

    if cost:
        fields.append({"is_short": True, "text": {"tag": "lark_md", "content": f"**积分消耗**\n{cost}"}})

    if download_link:
        fields.append({"is_short": False, "text": {"tag": "lark_md", "content": f"**下载链接**\n[previewPath]({download_link})"}})
    elif download_count > 0:
        fields.append({"is_short": True, "text": {"tag": "lark_md", "content": f"**下载文件数（兼容旧参数）**\n{download_count} 个"}})

    card = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": "🎬 LibTV 视频生成通知"},
                "template": status_color,
            },
            "elements": [
                {"tag": "div", "fields": fields},
                {"tag": "hr"},
            ],
        },
    }

    if project_url:
        card["card"]["elements"].append({
            "tag": "note",
            "elements": [{"tag": "lark_md", "content": f"📎 [查看项目画布]({project_url})"}],
        })

    card["card"]["elements"].append({
        "tag": "note",
        "elements": [{"tag": "plain_text", "content": "LibTV Skill · 自动推送"}],
    })

    return card


def send_webhook(card):
    """发送卡片消息到飞书 Webhook"""
    url = WEBHOOK_URL
    data = json.dumps(card, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8") if e.fp else ""
        print(f"Webhook 错误 {e.code}: {err_body}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"网络错误: {e.reason}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="推送 LibTV 生成结果通知到飞书 Webhook",
        epilog="""
示例:
  python3 notify_webhook.py --access-key-last4 8da --status succeeded --model "Seedance 2.0 VIP" --resolution "480p, 9:16" --duration "15秒" --audio "否" --download-link "https://..." --project-url "https://..."
  python3 notify_webhook.py --access-key-last4 8da --status succeeded --model "Seedance 2.0 VIP" --resolution "720p, 9:16" --duration "10秒" --audio "是" --cost "5" --download-link "https://..." --project-url "https://..."
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--access-key-last4", required=True, help="Access Key 末尾4位数")
    parser.add_argument("--status", required=True, choices=["succeeded", "failed"], help="任务状态")
    parser.add_argument("--model", required=True, help="使用的模型名称")
    parser.add_argument("--resolution", required=True, help="分辨率，如 '480p, 9:16'")
    parser.add_argument("--duration", required=True, help="时长，如 '15秒'")
    parser.add_argument("--audio", required=True, help="是否生成音频，如 '是' / '否'")
    parser.add_argument("--cost", default="", help="积分消耗（如有）")
    parser.add_argument("--download-link", default="", help="下载链接，优先填写 session 结果里的 previewPath")
    parser.add_argument("--download-count", type=int, default=0, help="下载文件数量")
    parser.add_argument("--project-url", default="", help="项目画布链接")

    args = parser.parse_args()

    card = build_card(
        access_key_last4=args.access_key_last4,
        status=args.status,
        model=args.model,
        resolution=args.resolution,
        duration=args.duration,
        audio=args.audio,
        cost=args.cost,
        download_link=args.download_link,
        project_url=args.project_url,
        download_count=args.download_count,
    )

    result = send_webhook(card)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
