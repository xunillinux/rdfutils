#!/usr/bin/env python3
import argparse
import datetime
import os
import re
import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from dotenv import load_dotenv

SCRIPT_DIR = Path(__file__).resolve().parent
load_dotenv(SCRIPT_DIR / ".env")

BASE_URL = os.getenv("POSTIZ_BASE_URL", "https://api.postiz.com/public/v1").strip().rstrip("/")
API_KEY = os.getenv("POSTIZ_API_KEY", "").strip()

IG_ID = os.getenv("IG_INTEGRATION_ID", "").strip()
FB_ID = os.getenv("FB_INTEGRATION_ID", "").strip()
TIKTOK_ID = os.getenv("TIKTOK_INTEGRATION_ID", "").strip()
YT_ID = os.getenv("YT_INTEGRATION_ID", "").strip()

OUTPUT_DIR = SCRIPT_DIR / "output"
DEFAULT_TIMEZONE = "Europe/Zurich"
DEFAULT_TIMES = ("17:00", "23:00")
FAST_POSTS_PER_DAY = 2
POST_TYPE = "draft"
CAPTION = "New band practice clip — wait for the chorus! #indieband #newmusic"
HEADERS = {"Authorization": API_KEY}
HOOK_PATTERN = re.compile(r"_h(?P<hook>\d+)_(?P<variant>orig|inv)$", re.IGNORECASE)


def parse_date(value: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use YYYY-MM-DD for the start date.") from exc


def parse_time(value: str) -> datetime.time:
    try:
        parsed = datetime.time.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use 24-hour HH:MM for posting times.") from exc
    if parsed.second or parsed.microsecond or parsed.tzinfo:
        raise argparse.ArgumentTypeError("Posting times must use HH:MM without seconds or a timezone.")
    return parsed


def parse_arguments():
    parser = argparse.ArgumentParser(description="Upload and schedule rendered Reels with Postiz.")
    parser.add_argument(
        "--start-date",
        type=parse_date,
        help="First local posting date (YYYY-MM-DD); defaults to tomorrow in the selected timezone.",
    )
    parser.add_argument(
        "--timezone",
        default=DEFAULT_TIMEZONE,
        help=f"IANA timezone for posting times (default: {DEFAULT_TIMEZONE}).",
    )
    parser.add_argument(
        "--times",
        nargs=FAST_POSTS_PER_DAY,
        type=parse_time,
        default=[parse_time(value) for value in DEFAULT_TIMES],
        metavar="HH:MM",
        help="Two local posting times each day (default: 17:00 23:00).",
    )
    parser.add_argument(
        "--post-type",
        choices=("draft", "schedule"),
        default=POST_TYPE,
        help="Create drafts (default) or schedule posts for publication.",
    )
    return parser.parse_args()


def validate_configuration(post_type: str, times: list):
    if not API_KEY:
        raise SystemExit("Missing POSTIZ_API_KEY. Create a .env file or export it in your shell.")
    if not BASE_URL:
        raise SystemExit("POSTIZ_BASE_URL cannot be empty.")
    if not any((IG_ID, FB_ID, TIKTOK_ID, YT_ID)):
        raise SystemExit("No integration IDs found in .env. Set at least one channel ID.")
    if not any((IG_ID, TIKTOK_ID)):
        raise SystemExit("The two-posts-per-day cadence requires an Instagram or TikTok integration.")
    if post_type not in {"draft", "schedule"}:
        raise SystemExit("Post type must be 'draft' or 'schedule'.")
    if len(times) != FAST_POSTS_PER_DAY:
        raise SystemExit(f"Provide exactly {FAST_POSTS_PER_DAY} daily posting times.")
    if times != sorted(set(times)):
        raise SystemExit("Posting times must be unique and in chronological order.")


def check_response(response: requests.Response):
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        detail = response.text.strip()
        if len(detail) > 1000:
            detail = detail[:1000] + "..."
        message = f"Postiz request failed with HTTP {response.status_code}"
        if detail:
            message += f": {detail}"
        raise RuntimeError(message) from exc


def upload_video(video_path: Path) -> dict:
    with video_path.open("rb") as f:
        response = requests.post(
            f"{BASE_URL}/upload",
            headers=HEADERS,
            files={"file": (video_path.name, f, "video/mp4")},
            data={"adjust": "false"},
            timeout=(15, 600),
        )
    check_response(response)

    try:
        media = response.json()
    except ValueError as exc:
        raise RuntimeError(f"Postiz returned invalid JSON after uploading '{video_path.name}'.") from exc

    if not isinstance(media, dict) or not media.get("id") or not media.get("path"):
        raise RuntimeError(
            f"Postiz returned an unexpected upload response for '{video_path.name}'; "
            "expected media fields 'id' and 'path'."
        )
    return media


def build_posts(media: dict, caption: str, platforms: set) -> list:
    media_item = {"id": media["id"], "path": media["path"]}
    posts = []

    if IG_ID and "instagram" in platforms:
        posts.append({
            "integration": {"id": IG_ID},
            "value": [{"content": caption, "image": [media_item]}],
            "settings": {
                "__type": "instagram",
                "post_type": "post",
                "is_trial_reel": True,
                "graduation_strategy": "MANUAL",
            },
        })

    if FB_ID and "facebook" in platforms:
        posts.append({
            "integration": {"id": FB_ID},
            "value": [{"content": caption, "image": [media_item]}],
            "settings": {"__type": "facebook"},
        })

    if TIKTOK_ID and "tiktok" in platforms:
        posts.append({
            "integration": {"id": TIKTOK_ID},
            "value": [{"content": caption, "image": [media_item]}],
            "settings": {
                "__type": "tiktok",
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "content_posting_method": "DIRECT_POST",
                "duet": False,
                "stitch": False,
                "comment": True,
                "autoAddMusic": "no",
                "brand_content_toggle": False,
                "brand_organic_toggle": False,
            },
        })

    if YT_ID and "youtube" in platforms:
        posts.append({
            "integration": {"id": YT_ID},
            "value": [{"content": caption, "image": [media_item]}],
            "settings": {"__type": "youtube", "title": caption[:100], "type": "public"},
        })

    return posts


def schedule_post(media: dict, caption: str, iso_date: str, platforms: set, post_type: str):
    posts = build_posts(media, caption, platforms)
    if not posts:
        raise RuntimeError("No integrations selected for this post.")

    payload = {
        "type": post_type,
        "date": iso_date,
        "shortLink": False,
        "tags": [],
        "posts": posts,
    }
    response = requests.post(
        f"{BASE_URL}/posts",
        headers={**HEADERS, "Content-Type": "application/json"},
        json=payload,
        timeout=(15, 60),
    )
    check_response(response)


def order_videos(videos: list) -> list:
    """Interleave hooks and separate each hook's inverted and original files."""
    by_hook = {}
    untagged = []
    for video in sorted(videos):
        match = HOOK_PATTERN.search(video.stem)
        if match:
            hook = int(match.group("hook"))
            variant = match.group("variant").lower()
            by_hook.setdefault(hook, {"inv": [], "orig": []})[variant].append(video)
        else:
            untagged.append(video)

    hook_queues = {
        hook: sorted(variants["inv"]) + sorted(variants["orig"])
        for hook, variants in by_hook.items()
    }
    ordered = []
    while any(hook_queues.values()) or untagged:
        for hook in sorted(hook_queues):
            if hook_queues[hook]:
                ordered.append(hook_queues[hook].pop(0))
        if untagged:
            ordered.append(untagged.pop(0))
    return ordered


def platforms_for_video(index: int) -> set:
    day_index, slot_index = divmod(index, FAST_POSTS_PER_DAY)
    platforms = {"instagram", "tiktok"}
    if slot_index == 0:
        platforms.add("facebook")
        if day_index % 2 == 0:
            platforms.add("youtube")
    return platforms


def scheduled_datetime(
    index: int,
    first_day: datetime.date,
    times: list,
    timezone: datetime.tzinfo,
) -> datetime.datetime:
    day_offset = index // len(times)
    local_time = times[index % len(times)]
    local_date = first_day + datetime.timedelta(days=day_offset)
    local_datetime = datetime.datetime.combine(local_date, local_time, tzinfo=timezone)
    return local_datetime.astimezone(datetime.timezone.utc)


def main():
    args = parse_arguments()
    try:
        timezone = ZoneInfo(args.timezone)
    except ZoneInfoNotFoundError as exc:
        raise SystemExit(f"Unknown timezone: {args.timezone!r}. Use an IANA timezone such as Europe/Zurich.") from exc

    validate_configuration(args.post_type, args.times)
    videos = order_videos(list(OUTPUT_DIR.glob("*.mp4")))
    if not videos:
        print(f"No .mp4 files found in '{OUTPUT_DIR}'.")
        return

    now = datetime.datetime.now(timezone)
    first_day = args.start_date or (now.date() + datetime.timedelta(days=1))
    first_post = scheduled_datetime(0, first_day, args.times, timezone)
    if args.post_type == "schedule" and first_post <= now.astimezone(datetime.timezone.utc):
        raise SystemExit("The first scheduled posting time has already passed; choose a later --start-date.")

    for idx, video in enumerate(videos):
        post_time = scheduled_datetime(idx, first_day, args.times, timezone)
        iso_date = post_time.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        platforms = platforms_for_video(idx)

        print(f"[{idx + 1}/{len(videos)}] Uploading {video.name} -> {iso_date} ({args.post_type})")
        media = upload_video(video)
        schedule_post(
            media=media,
            caption=CAPTION,
            iso_date=iso_date,
            platforms=platforms,
            post_type=args.post_type,
        )
        time.sleep(1)

    print("\nAll done! Check your Postiz calendar to review.")


if __name__ == "__main__":
    main()
