#!/usr/bin/env python3
"""Collect weekly LinkedIn scheduling and performance evidence from Buffer."""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

from buffer_api import BufferAPIError, aggregated_metrics, discover_linkedin_channel, fetch_channel_posts, fetch_post

ROOT = Path(__file__).resolve().parents[1]
REPORT_FILE = ROOT / "social" / "weekly_report.json"


def as_utc(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    start = (now - dt.timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = now.replace(microsecond=0)
    organization_id, channel = discover_linkedin_channel()
    channel_id = channel["id"]

    aggregate = aggregated_metrics(
        organization_id,
        channel_id,
        start.isoformat(timespec="seconds").replace("+00:00", "Z"),
        end.isoformat(timespec="seconds").replace("+00:00", "Z"),
    )
    posts = fetch_channel_posts(organization_id, channel_id)
    recent_posts: list[dict[str, Any]] = []
    scheduled_posts: list[dict[str, Any]] = []

    for item in posts:
        due_at = item.get("dueAt")
        if not due_at:
            continue
        try:
            date = as_utc(str(due_at))
        except ValueError:
            continue
        status = str(item.get("status", "")).lower()
        if start <= date <= end and status == "sent":
            full = fetch_post(str(item["id"]))
            recent_posts.append({
                "id": full.get("id"),
                "due_at": full.get("dueAt"),
                "status": full.get("status"),
                "text_excerpt": str(full.get("text", ""))[:180],
                "metrics": full.get("metrics") or [],
                "metrics_updated_at": full.get("metricsUpdatedAt"),
            })
        elif date > now and status in {"scheduled", "pending"}:
            scheduled_posts.append({
                "id": item.get("id"),
                "due_at": item.get("dueAt"),
                "status": item.get("status"),
            })

    metrics = aggregate.get("metrics") or []
    report = {
        "schema_version": 1,
        "generated_at": now.isoformat(timespec="seconds"),
        "timezone_for_display": "Asia/Tehran",
        "period_utc": {"from": start.isoformat(), "to": end.isoformat()},
        "channel": {
            "organization_id": organization_id,
            "channel_id": channel_id,
            "name": channel.get("name", ""),
            "service": channel.get("service", ""),
        },
        "metrics_available": bool(aggregate.get("metricsUpdatedAt") or metrics),
        "metrics_updated_at": aggregate.get("metricsUpdatedAt"),
        "aggregate_metrics": metrics,
        "published_posts": recent_posts,
        "upcoming_scheduled_posts": scheduled_posts,
        "notes": [
            "Buffer refreshes social metrics on a daily cadence; recent posts may have no metrics yet.",
            "A missing metric is unavailable/not reported, not zero.",
            "Scheduled is not the same as published; only status=sent is counted as published.",
        ],
    }
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Saved weekly LinkedIn audit to {REPORT_FILE.relative_to(ROOT)}.")
    print(f"[INFO] Published posts: {len(recent_posts)}; upcoming scheduled: {len(scheduled_posts)}; metrics available: {report['metrics_available']}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (BufferAPIError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"[ERROR] LinkedIn review stopped safely: {exc}", file=sys.stderr)
        raise SystemExit(1)
