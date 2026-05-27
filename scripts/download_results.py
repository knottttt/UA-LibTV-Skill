#!/usr/bin/env python3
"""下载生成结果：从会话中提取所有图片/视频 URL 并批量下载到本地"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(__file__))


BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)


def build_headers(referer: str) -> dict:
    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": "*/*",
    }
    if referer:
        headers["Referer"] = referer
    return headers


def download_with_urllib(url: str, filepath: str, headers: dict, timeout: int) -> str:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        with open(filepath, "wb") as f:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
    return filepath


def download_with_curl(url: str, filepath: str, headers: dict, timeout: int) -> str:
    command = [
        "curl.exe",
        "--location",
        "--fail",
        "--silent",
        "--show-error",
        "--output",
        filepath,
        "--user-agent",
        headers["User-Agent"],
        "--max-time",
        str(timeout),
    ]
    if "Referer" in headers:
        command.extend(["--referer", headers["Referer"]])
    if "Accept" in headers:
        command.extend(["--header", f"Accept: {headers['Accept']}"])
    command.append(url)
    subprocess.run(command, check=True)
    return filepath


def download_with_powershell(url: str, filepath: str, headers: dict, timeout: int) -> str:
    header_json = json.dumps(headers, ensure_ascii=False)
    script = (
        "$ProgressPreference='SilentlyContinue';"
        "$obj = ConvertFrom-Json @'"
        f"{header_json}"
        "'@;"
        "$headers = @{};"
        "$obj.PSObject.Properties | ForEach-Object { $headers[$_.Name] = $_.Value };"
        f"Invoke-WebRequest -Uri '{url}' -Headers $headers -OutFile '{filepath}' -TimeoutSec {timeout}"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        check=True,
    )
    return filepath


def download_one(url: str, filepath: str, backend: str, headers: dict, timeout: int) -> str:
    if backend == "urllib":
        return download_with_urllib(url, filepath, headers, timeout)
    if backend == "curl":
        return download_with_curl(url, filepath, headers, timeout)
    if backend == "powershell":
        return download_with_powershell(url, filepath, headers, timeout)
    raise ValueError(f"不支持的 backend: {backend}")


def extract_download_targets(messages):
    """从会话消息中提取可下载结果，优先 originalPath / url，其次 previewPath。"""
    targets = []
    url_pattern = re.compile(r'https://libtv-res\.liblib\.art/[^\s"\'<>]+\.(?:png|jpg|jpeg|webp|mp4|mov|webm)')

    for msg in messages:
        content = msg.get("content", "")
        if not content or not isinstance(content, str):
            continue

        # 从 task_result 中提取（toolmsg 返回的结果）
        if msg.get("role") == "tool":
            try:
                data = json.loads(content)
                task_result = data.get("task_result", {})
                for img in task_result.get("images", []):
                    original = img.get("originalPath", "")
                    preview = img.get("previewPath", "")
                    direct = img.get("url", "")
                    url = original or direct or preview
                    if url:
                        targets.append({
                            "url": url,
                            "original_url": original,
                            "direct_url": direct,
                            "preview_url": preview,
                            "kind": "image",
                            "variant": "original" if original else ("direct" if direct else "preview"),
                            "message_id": msg.get("id", ""),
                        })
                for vid in task_result.get("videos", []):
                    original = vid.get("originalPath", "")
                    preview = vid.get("previewPath", "")
                    direct = vid.get("url", "")
                    url = original or direct or preview
                    if url:
                        targets.append({
                            "url": url,
                            "original_url": original,
                            "direct_url": direct,
                            "preview_url": preview,
                            "kind": "video",
                            "variant": "original" if original else ("direct" if direct else "preview"),
                            "message_id": msg.get("id", ""),
                        })
            except (json.JSONDecodeError, AttributeError):
                pass

        # 从 assistant 文本消息中提取 URL
        if msg.get("role") == "assistant":
            found = url_pattern.findall(content)
            for url in found:
                targets.append({
                    "url": url,
                    "kind": "unknown",
                    "variant": "assistant_text",
                    "message_id": msg.get("id", ""),
                })

    # 去重保序
    seen = set()
    unique = []
    for item in targets:
        url = item["url"]
        if url not in seen:
            seen.add(url)
            unique.append(item)
    return unique


def download_file(url, filepath, backend, headers, timeout):
    """下载单个文件"""
    try:
        download_one(url, filepath, backend, headers, timeout)
        return filepath, None
    except Exception as e:
        return filepath, str(e)


def build_file_info(filepath):
    abs_path = os.path.abspath(filepath)
    sha256 = hashlib.sha256()
    with open(abs_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            sha256.update(chunk)
    return {
        "file": abs_path,
        "size": os.path.getsize(abs_path),
        "sha256": sha256.hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(
        description="下载会话中生成的图片/视频到本地",
        epilog="""
使用方式:
  # 从会话自动提取并下载所有结果
  python3 download_results.py SESSION_ID

  # 指定输出目录
  python3 download_results.py SESSION_ID --output-dir ~/Desktop/my_project

  # 指定文件名前缀
  python3 download_results.py SESSION_ID --prefix "storyboard"

  # 直接下载指定 URL 列表
  python3 download_results.py --urls URL1 URL2 URL3 --output-dir ./output

  # 指定下载后端（默认 curl）
  python3 download_results.py SESSION_ID --backend curl
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("session_id", nargs="?", default="", help="会话 ID，自动提取该会话所有生成结果的 URL")
    parser.add_argument("--urls", nargs="+", default=[], help="直接指定要下载的 URL 列表（不需要 session_id）")
    parser.add_argument("--output-dir", default="", help="输出目录（默认 ~/Downloads/libtv_results/）")
    parser.add_argument("--prefix", default="", help="文件名前缀（如 'storyboard' → storyboard_01.png）")
    parser.add_argument("--workers", type=int, default=5, help="并行下载线程数（默认 5）")
    parser.add_argument(
        "--backend",
        choices=["urllib", "curl", "powershell"],
        default="curl",
        help="下载后端，默认 curl",
    )
    parser.add_argument(
        "--referer",
        default="https://www.liblib.tv/",
        help="可选 Referer，默认 https://www.liblib.tv/",
    )
    parser.add_argument("--timeout", type=int, default=120, help="超时秒数，默认 120")
    args = parser.parse_args()

    # 收集 URL
    urls = list(args.urls)
    if args.session_id:
        from _common import query_session

        data = query_session(args.session_id)
        messages = data.get("messages", [])
        extracted = extract_download_targets(messages)
        urls.extend([item["url"] for item in extracted])

    if not urls:
        print(json.dumps({"error": "未找到可下载的图片/视频 URL", "downloaded": []}, ensure_ascii=False, indent=2))
        sys.exit(1)

    # 准备输出目录
    output_dir = args.output_dir or os.path.expanduser("~/Downloads/libtv_results")
    os.makedirs(output_dir, exist_ok=True)
    headers = build_headers(args.referer)

    # 构建下载任务
    tasks = []
    for i, url in enumerate(urls, 1):
        ext = os.path.splitext(url.split("?")[0])[-1] or ".png"
        if args.prefix:
            filename = f"{args.prefix}_{i:02d}{ext}"
        else:
            filename = f"{i:02d}{ext}"
        filepath = os.path.join(output_dir, filename)
        tasks.append((url, filepath))

    # 并行下载
    results = []
    errors = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(download_file, url, fp, args.backend, headers, args.timeout): (url, fp)
            for url, fp in tasks
        }
        for future in as_completed(futures):
            fp, err = future.result()
            if err:
                errors.append({"file": fp, "error": err})
            else:
                results.append(fp)

    # 按文件名排序输出
    results.sort()
    file_infos = [build_file_info(path) for path in results]

    output = {
        "backend": args.backend,
        "output_dir": output_dir,
        "downloaded": results,
        "files": file_infos,
        "total": len(results),
    }
    if args.session_id:
        output["sources"] = extracted
        preview_only = [item for item in extracted if item["variant"] == "preview"]
        if preview_only:
            output["note"] = "部分结果仅通过 session API 暴露 previewPath；若 originalPath 为空，则无法从该接口拿到原始文件 URL。"
    if errors:
        output["errors"] = errors

    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
