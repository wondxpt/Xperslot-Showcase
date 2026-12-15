#!/usr/bin/env python3
"""Verify the committed JPEGs are publicly reachable before Metricool uses them."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE_FILE = ROOT / "social" / "content_queue.json"


def main() -> None:
    queue=json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    posts=queue.get("posts",[])
    if len(posts)!=2 or queue.get("status")!="assets_ready":
        raise SystemExit("Queue is not in assets_ready state; refusing to mark it verified.")
    for post in posts:
        url=str(post.get("image_url",""))
        if not url.startswith("https://raw.githubusercontent.com/"):
            raise SystemExit(f"{post.get('post_key')}: image URL is not a public raw GitHub URL.")
        request=urllib.request.Request(url,method="GET",headers={"User-Agent":"xperslot-linkedin-asset-check/1.0"})
        try:
            with urllib.request.urlopen(request,timeout=25) as response:
                content_type=response.headers.get("Content-Type","").lower()
                data=response.read(64)
                if response.status!=200 or "image/jpeg" not in content_type or not data.startswith(b"\xff\xd8"):
                    raise SystemExit(f"{post.get('post_key')}: public URL failed JPEG verification (HTTP {response.status}, {content_type}).")
        except urllib.error.URLError as exc:
            raise SystemExit(f"{post.get('post_key')}: public image URL could not be fetched: {exc.reason}") from exc
        post["assets_status"]="verified"
        print(f"[OK] Public image verified: {url}")
    queue["status"]="assets_verified"
    queue["assets_status"]="verified"
    queue["assets_verified_at_utc"]=__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
    QUEUE_FILE.write_text(json.dumps(queue,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
