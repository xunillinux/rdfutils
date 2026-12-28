#!/usr/bin/env python3
import argparse
import csv
import platform
import subprocess
from pathlib import Path

# === DEFAULTS ===
DEFAULT_INPUT_DIR = Path("input")
DEFAULT_OUTPUT_DIR = Path("output")
DEFAULT_HOOKS_CSV = Path("hooks.csv")
DEFAULT_HEIGHT = 0.25        # 25% from top (clears IG header, avoids captions)
FONT_SIZE_RATIO = 0.055      # ~60px on a 1080px-wide vertical Reel
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}


def detect_default_font() -> str:
    """Pick a local bold/clean font in fonts/ if present, else OS fallback."""
    local_fonts = sorted(Path("fonts").glob("*.ttf")) + sorted(Path("fonts").glob("*.otf"))
    if local_fonts:
        return str(local_fonts[0])

    if platform.system() == "Darwin":
        candidates = [
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]

    for path in candidates:
        if Path(path).exists():
            return path
    return ""


def load_hooks(csv_path: Path):
    hooks = []
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text = (row.get("text") or "").strip()
            if not text:
                continue
            raw_h = (row.get("height") or "").strip()
            try:
                height = float(raw_h) if raw_h else DEFAULT_HEIGHT
            except ValueError:
                height = DEFAULT_HEIGHT
            hooks.append((text, height))
    return hooks


def escape_drawtext(text: str) -> str:
    """Escape characters that break FFmpeg's drawtext filter."""
    text = text.replace("\\n", "\n")
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
    )


def build_video(
    video: Path,
    output_dir: Path,
    hook_idx: int,
    text: str,
    height: float,
    inverted: bool,
    font_path: str,
    fast_mac: bool,
):
    suffix = "inv" if inverted else "orig"
    out_file = output_dir / f"{video.stem}_h{hook_idx:02d}_{suffix}.mp4"

    safe_text = escape_drawtext(text)
    filters = []
    if inverted:
        filters.append("hflip")

    font_opt = f"fontfile='{font_path}':" if font_path else ""
    drawtext = (
        f"drawtext={font_opt}"
        f"text='{safe_text}'"
        f":fontcolor=white"
        f":fontsize=w*{FONT_SIZE_RATIO}"
        f":x=(w-text_w)/2"
        f":y=h*{height}"
        f":borderw=4:bordercolor=black@0.85"
    )
    filters.append(drawtext)

    if fast_mac and platform.system() == "Darwin":
        vcodec_args = ["-c:v", "h264_videotoolbox", "-b:v", "8M"]
    else:
        vcodec_args = ["-c:v", "libx264", "-preset", "fast", "-crf", "20"]

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video),
        "-vf", ",".join(filters),
        *vcodec_args,
        "-c:a", "copy",
        str(out_file),
    ]

    print(f"Rendering: {out_file.name}")
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description="Batch add hooks & flip Reels via FFmpeg.")
    parser.add_argument("-i", "--input", type=Path, default=DEFAULT_INPUT_DIR, help="Input folder (default: input)")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output folder (default: output)")
    parser.add_argument("-c", "--csv", type=Path, default=DEFAULT_HOOKS_CSV, help="Hooks CSV file (default: hooks.csv)")
    parser.add_argument("-f", "--font", type=str, default=None, help="Path to .ttf/.otf font file")
    parser.add_argument("--no-invert", action="store_true", help="Skip creating flipped versions")
    parser.add_argument("--fast-mac", action="store_true", help="Use Apple VideoToolbox hardware encoding on macOS")
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(f"Input folder not found: {args.input}")
    if not args.csv.exists():
        raise SystemExit(f"Hooks CSV not found: {args.csv}")

    args.output.mkdir(parents=True, exist_ok=True)
    font_path = args.font or detect_default_font()
    hooks = load_hooks(args.csv)
    videos = sorted(p for p in args.input.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS)

    if not videos or not hooks:
        raise SystemExit("Make sure your input folder has videos and hooks.csv has at least one row.")

    variants = 1 if args.no_invert else 2
    total = len(videos) * len(hooks) * variants
    print(f"OS: {platform.system()} | Font: {font_path or 'FFmpeg default'}")
    print(f"Batch: {len(videos)} videos x {len(hooks)} hooks x {variants} variant(s) = {total} outputs\n")

    for video in videos:
        for idx, (text, height) in enumerate(hooks, start=1):
            build_video(video, args.output, idx, text, height, False, font_path, args.fast_mac)
            if not args.no_invert:
                build_video(video, args.output, idx, text, height, True, font_path, args.fast_mac)

    print(f"\nDone! Files saved in '{args.output}/'.")


if __name__ == "__main__":
    main()
