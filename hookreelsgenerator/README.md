# Band Reels Batch Generator

Turns raw vertical videos + a CSV of hooks into ready-to-post Reels (original + horizontally flipped) using FFmpeg. Works on both **macOS** and **Linux**.

## Prerequisites
- **macOS:** `brew install ffmpeg`
- **Linux (Ubuntu/Debian):** `sudo apt install ffmpeg fonts-dejavu-core`
- **Python 3.8+** (already installed on most Macs/Linux)

## Setup
1. Put your edited `.mp4`, `.mov`, or `.m4v` files in `input/`.
2. Edit `hooks.csv` with your hook text and optional `height` (`0.0` = top, `1.0` = bottom, blank = `0.25`).
3. *(Optional)* Drop a `.ttf` or `.otf` font (like `Montserrat-ExtraBold.ttf`) into `fonts/` — the script picks it up automatically.

## Usage

Run with default folders (`input/`, `output/`, `hooks.csv`):
```bash
python3 generate_reels.py
