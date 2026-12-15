#!/usr/bin/env python3
"""Schedule exactly two approved queue items as image posts through Buffer."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from buffer_api import (
    BufferAPIError,
    create_scheduled_image_post,
    discover_linkedin_channel,
    fetch_channel_posts,
    fetch_post,
)

ROOT = Path(__file__).resolve().parents[1]
QUEUE_FILE = ROOT / "social" / "content_queue.json"
LOG_FILE = ROOT / "social" / "buffer_publish_log.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "wondxpt/Xperslot-Showcase")
ASSET_SHA = os.environ.get("ASSET_COMMIT_SHA", "").strip()
DRY_RUN = os.environ.get("DRY_RUN", "false").strip().lower() in {"1", "true", "yes"}


def parse_date(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"Schedule time must include a timezone offset: {value}")
    return parsed


def utc_string(value: str) -> str:
    parsed = parse_date(value).astimezone(dt.timezone.utc)
    return parsed.isoformat(timespec="seconds").replace("+00:00", "Z")


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()
    return slug[:60] or "linkedin-post"


def verify_public_image(url: str) -> None:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "xperslot-linkedin-publisher/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            content_type = response.headers.get("Content-Type", "").lower()
            if response.status != 200:
                raise RuntimeError(f"Image URL returned HTTP {response.status}: {url}")
            if "image/jpeg" not in content_type and "image/jpg" not in content_type:
                raise RuntimeError(f"Image URL is not served as JPEG (Content-Type: {content_type or 'unknown'}): {url}")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Image URL returned HTTP {exc.code}: {url}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not verify image URL {url}: {exc.reason}") from exc


def load_log() -> dict[str, Any]:
    if not LOG_FILE.exists():
        return {"schema_version": 1, "runs": [], "posts": []}
    try:
        value = json.loads(LOG_FILE.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            value.setdefault("schema_version", 1)
            value.setdefault("runs", [])
            value.setdefault("posts", [])
            return value
    except (OSError, json.JSONDecodeError):
        pass
    raise RuntimeError("The Buffer publish log is unreadable; refusing to overwrite it.")


def find_existing(posts: list[dict[str, Any]], text: str, due_at: str) -> dict[str, Any] | None:
    wanted_time = parse_date(due_at).astimezone(dt.timezone.utc).replace(microsecond=0)
    for post in posts:
        if str(post.get("text", "")).strip() != text.strip():
            continue
        posted_time = post.get("dueAt")
        if not posted_time:
            continue
        try:
            actual_time = parse_date(str(posted_time)).astimezone(dt.timezone.utc).replace(microsecond=0)
        except ValueError:
            continue
        if actual_time == wanted_time:
            return post
    return None


def main() -> int:
    if not ASSET_SHA:
        raise RuntimeError("ASSET_COMMIT_SHA is missing. The image assets must be committed before Buffer scheduling.")
    queue = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    week_start = str(queue.get("week_start", "")).strip()
    items = queue.get("posts", [])
    if not week_start or len(items) != 2:
        raise RuntimeError("social/content_queue.json must contain a week_start and exactly two ready posts.")
    if any(item.get("status") != "ready" for item in items):
        raise RuntimeError("Both queue items must be marked ready before scheduling.")

    organization_id, channel = discover_linkedin_channel()
    channel_id = channel["id"]
    existing_posts = fetch_channel_posts(organization_id, channel_id)
    now = dt.datetime.now(dt.timezone.utc)
    run = {
        "at": now.isoformat(timespec="seconds"),
        "week_start": week_start,
        "mode": "dry_run" if DRY_RUN else "live",
        "organization_id": organization_id,
        "channel_id": channel_id,
        "channel_name": channel.get("name", ""),
        "items": [],
    }

    for item in items:
        post_key = str(item.get("post_key", "")).strip()
        text = str(item.get("text", "")).strip()
        schedule_at = str(item.get("schedule_at", "")).strip()
        if not post_key or not text or not schedule_at:
            raise RuntimeError("Each queue item needs post_key, text and schedule_at.")
        if len(text) > 2900:
            raise RuntimeError(f"{post_key}: text is longer than the 2,900-character safety limit.")
        due_at = utc_string(schedule_at)
        due_dt = parse_date(due_at)
        if due_dt <= now + dt.timedelta(minutes=30):
            raise RuntimeError(f"{post_key}: scheduled time must be at least 30 minutes in the future.")
        slug = safe_slug(post_key)
        relative_image = f"social-assets/{week_start}/{slug}.jpg"
        image_url = f"https://raw.githubusercontent.com/{REPO}/{ASSET_SHA}/{relative_image}"
        verify_public_image(image_url)

        duplicate = find_existing(existing_posts, text, due_at)
        if duplicate:
            item_result = {
                "post_key": post_key,
                "post_id": duplicate.get("id"),
                "status": duplicate.get("status", "existing"),
                "due_at": duplicate.get("dueAt"),
                "image_url": image_url,
                "action": "deduplicated_existing_post",
            }
            print(f"[SKIP] {post_key} already exists in Buffer as {duplicate.get('id')}.")
        elif DRY_RUN:
            item_result = {
                "post_key": post_key,
                "post_id": None,
                "status": "DRY_RUN",
                "due_at": due_at,
                "image_url": image_url,
                "action": "validated_no_post_created",
            }
            print(f"[DRY RUN] {post_key} would be scheduled for {due_at}.")
        else:
            created = create_scheduled_image_post(
                channel_id=channel_id,
                text=text,
                due_at_utc=due_at,
                image_url=image_url,
            )
            post_id = str(created["id"])
            readback = fetch_post(post_id)
            returned_time = parse_date(str(readback["dueAt"])).astimezone(dt.timezone.utc).replace(microsecond=0)
            if returned_time != due_dt.replace(microsecond=0):
                raise RuntimeError(f"{post_key}: Buffer returned a different schedule time after read-back.")
            if str(readback.get("status", "")).lower() not in {"scheduled", "pending"}:
                raise RuntimeError(f"{post_key}: Buffer read-back status is {readback.get('status')!r}, not scheduled.")
            if not readback.get("assets"):
                raise RuntimeError(f"{post_key}: Buffer read-back did not include the image asset.")
            item_result = {
                "post_key": post_key,
                "post_id": post_id,
                "status": readback.get("status"),
                "due_at": readback.get("dueAt"),
                "image_url": image_url,
                "assets": readback.get("assets", []),
                "action": "created_and_read_back",
                "content_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
            print(f"[OK] Scheduled {post_key} as Buffer post {post_id}.")
        run["items"].append(item_result)

    log = load_log()
    log["runs"].append(run)
    known = {p.get("post_key") for p in log["posts"]}
    for item_result in run["items"]:
        if item_result["post_key"] not in known and item_result.get("post_id"):
            log["posts"].append(item_result)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Updated {LOG_FILE.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (BufferAPIError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"[ERROR] LinkedIn publisher stopped safely: {exc}", file=sys.stderr)
        raise SystemExit(1)
