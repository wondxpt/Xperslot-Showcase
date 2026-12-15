#!/usr/bin/env python3
"""Create original, brand-consistent LinkedIn graphics using Pillow."""
from __future__ import annotations

import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
QUEUE_FILE = ROOT / "social" / "content_queue.json"
WIDTH, HEIGHT = 1200, 627

PALETTES = {
    "product": ((11, 24, 48), (22, 87, 104), (95, 220, 197), (242, 248, 251)),
    "engineering": ((20, 27, 55), (69, 61, 130), (153, 170, 255), (246, 247, 252)),
    "collaboration": ((19, 36, 55), (10, 112, 121), (255, 195, 115), (250, 249, 244)),
}


def font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    words = str(text or "").split()
    lines: list[str] = []
    line = ""
    for word in words:
        trial = f"{line} {word}".strip()
        if line and draw.textbbox((0, 0), trial, font=fnt)[2] > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def make_card(post: dict, output: Path) -> None:
    theme = str(post.get("image_theme", "product")).lower()
    palette = PALETTES.get(theme, PALETTES["product"])
    top, bottom, accent, light = palette
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()
    for y in range(HEIGHT):
        t = y / max(1, HEIGHT - 1)
        color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        for x in range(WIDTH):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image, "RGBA")

    # Soft decorative geometry.
    draw.ellipse((875, -220, 1390, 295), fill=(*accent, 32))
    draw.ellipse((825, 365, 1310, 850), fill=(255, 255, 255, 15))
    draw.line((55, 565, 1145, 565), fill=(255, 255, 255, 48), width=2)

    rounded(draw, (64, 54, 350, 103), 24, fill=(255, 255, 255, 28), outline=(255, 255, 255, 55), width=1)
    draw.text((88, 66), str(post.get("image_label", "XPERTSLOT")).upper()[:32], font=font(23, True), fill=light)

    heading = str(post.get("image_headline", "One service. Two focused experiences."))
    subheading = str(post.get("image_subtitle", "Customer booking and business operations."))

    heading_font = font(57, True)
    y = 160
    for line in wrap_text(draw, heading, heading_font, 610)[:3]:
        draw.text((66, y), line, font=heading_font, fill=(255, 255, 255, 255), stroke_width=0)
        y += 72

    sub_font = font(27, False)
    y += 8
    for line in wrap_text(draw, subheading, sub_font, 570)[:3]:
        draw.text((70, y), line, font=sub_font, fill=(227, 237, 244, 255))
        y += 40

    # Two distinct experience cards: a booking flow and an operator workspace.
    cards = [
        (695, 148, 920, 475, "CUSTOMER APP", "Find a service", "Choose a time", "Confirm booking"),
        (945, 148, 1168, 475, "BUSINESS APP", "Manage calendar", "Handle requests", "Connect with clients"),
    ]
    for left, top_y, right, bottom_y, title, row1, row2, row3 in cards:
        rounded(draw, (left + 9, top_y + 12, right + 9, bottom_y + 12), 28, fill=(0, 0, 0, 38))
        rounded(draw, (left, top_y, right, bottom_y), 28, fill=(250, 252, 255, 247))
        rounded(draw, (left + 18, top_y + 18, right - 18, top_y + 62), 14, fill=(*accent, 255))
        draw.text((left + 30, top_y + 29), title, font=font(15, True), fill=(12, 31, 51, 255))
        rows = [row1, row2, row3]
        ry = top_y + 93
        for index, label in enumerate(rows):
            rounded(draw, (left + 20, ry, right - 20, ry + 54), 13, fill=(237, 242, 247, 255))
            draw.ellipse((left + 32, ry + 17, left + 52, ry + 37), fill=(*accent, 255))
            draw.text((left + 63, ry + 17), label[:18], font=font(14, True), fill=(31, 49, 66, 255))
            ry += 67

    draw.text((68, 583), "PRODUCT NOTES  •  CUSTOMER EXPERIENCE  •  BUSINESS TOOLS", font=font(16, True), fill=(221, 235, 242, 230))
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, "JPEG", quality=91, optimize=True, progressive=True)


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower()
    return slug[:60] or "linkedin-post"


def main() -> None:
    queue = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    week = str(queue.get("week_start", ""))
    posts = queue.get("posts", [])
    if not week or len(posts) != 2:
        raise SystemExit("social/content_queue.json must contain week_start and exactly two posts.")
    for post in posts:
        if post.get("status") != "ready":
            raise SystemExit(f"Post {post.get('post_key')} is not marked ready.")
        required = ("post_key", "image_headline", "image_subtitle", "schedule_at", "text")
        missing = [key for key in required if not str(post.get(key, "")).strip()]
        if missing:
            raise SystemExit(f"Post {post.get('post_key', '(unknown)')} is missing fields: {', '.join(missing)}")
        path = ROOT / "social-assets" / week / f"{safe_slug(post['post_key'])}.jpg"
        make_card(post, path)
        print(f"[OK] Rendered {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
