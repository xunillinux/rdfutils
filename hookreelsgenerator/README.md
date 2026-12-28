# Band Reels Batch Generator & Postiz Scheduler

Turn raw vertical band practice videos and a CSV of hooks into ready-to-post Reels (original + horizontally flipped) using **FFmpeg**, then batch-schedule them across Instagram, Facebook, TikTok, and YouTube Shorts using the **Postiz REST API**.

Works on both **macOS** and **Linux**.

---

## Project Structure

```text
rdfutils/
└── hookreelsgenerator/
    ├── input/               # Drop your raw .mp4 / .mov / .m4v edits here
    ├── output/              # Generated Reels land here (auto-created)
    ├── fonts/               # Optional: drop a .ttf/.otf font (e.g., Montserrat-ExtraBold.ttf)
    ├── hooks.csv            # Hook text + optional vertical placement (0.0 - 1.0)
    ├── generate_reels.py    # Cross-platform FFmpeg batch renderer
    ├── schedule_postiz.py   # Postiz API batch uploader & scheduler
    ├── requirements.txt     # Python dependencies for Postiz uploading
    ├── .env.example         # Safe template showing required environment variables
    └── .env                 # Your real local API keys & IDs (NEVER commit this)
```

---

## Step 1: First-Time Setup (macOS & Linux)

> **How to open Terminal on Mac:** Press `Command (⌘) + Space`, type `Terminal`, and press `Return`.

### A. Install Homebrew (macOS only, if missing)
Check if you already have Homebrew by pasting this and pressing `Return`:
```bash
brew --version
```

If it says `command not found`, install Homebrew with this one-line command:
```bash
/bin/bash -c "$(curl -fsSL [https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh](https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh))"
```

* **Password tip:** When it asks for `Password:`, type the password you use to unlock your Mac and press `Return`. **Nothing will show up as you type** (no dots or stars)—that is normal.
* When it says `Press RETURN/ENTER to continue`, press `Return`.
* When it finishes, **close Terminal and open a new Terminal window** (or run the two `Next steps` lines shown at the end of the install output on Apple Silicon Macs).

### B. Install Git
* **macOS:**
```bash
brew install git
```

* **Linux (Ubuntu / Debian):**
```bash
sudo apt update && sudo apt install -y git
```

* **Verify installation:**
```bash
git --version
```

### C. Install FFmpeg
* **macOS:**
```bash
brew install ffmpeg
```

* **Linux (Ubuntu / Debian):**
```bash
sudo apt update && sudo apt install -y ffmpeg fonts-dejavu-core
```

* **Verify installation:**
```bash
ffmpeg -version
```

### D. Install Python 3 (if missing)
Check if Python 3 is installed:
```bash
python3 --version
```

Use Python 3.9 or newer (the scheduler uses the standard-library `zoneinfo` module). If Python is missing or older than 3.9, install a newer version:
* **macOS:**
```bash
brew install python
```

* **Linux (Ubuntu / Debian):**
```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip
```

---

## Step 2: Set Up the Repository & Virtual Environment

Clone the repository and move into the project folder:
```bash
git clone [https://github.com/xunillinux/rdfutils.git](https://github.com/xunillinux/rdfutils.git)
cd rdfutils/hookreelsgenerator
```

Create and activate a virtual environment:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install Python packages:
```bash
pip install -r requirements.txt
```

> **Note:** `generate_reels.py` uses only the Python standard library. The packages in `requirements.txt` (`requests` and `python-dotenv`) are used by `schedule_postiz.py`.

---

## Step 3: Prepare Your Hooks (`hooks.csv`)

Edit `hooks.csv` with your hooks and optional vertical height placement (`0.0` = top edge, `1.0` = bottom edge). Leave `height` blank to use the default Instagram-safe upper-third position (`0.25`).

* Use `\n` for manual line breaks.
* Wrap text in double quotes (`"..."`) if it contains a comma.

```csv
text,height
POV: you're the only person in the room\nand we're playing this for you,0.22
Wait for the switch at 0:08,0.25
Rehearsal day 3: this is where\nthe harmony finally landed,0.22
"No studio, no autotune—just\n4 friends in a loud garage",0.22
Describe this song in one word,0.28
```

---

## Step 4: Configure Fonts (Optional)

By default, the script auto-detects a clean system font (`Helvetica Neue` on macOS, `DejaVu Sans Bold` on Linux).

For the closest match to Instagram's classic bold Reels hook look, download a free `.ttf` or `.otf` font such as **Montserrat ExtraBold** or **Inter Bold** and drop it into the `fonts/` folder—the script picks it up automatically.

---

## Step 5: Render Your Reels with FFmpeg

1. Place your edited vertical videos (`.mp4`, `.mov`, or `.m4v`) into `input/`.
   * *Note: Audio is copied untouched, so make sure your band's music is already mixed into the video.*
2. Run the generator:
```bash
python3 generate_reels.py
```

*(For example, 10 input videos × 10 hooks × 2 orientations = **200 rendered videos** in `output/`.)*

### Useful Flags
* **Faster rendering on Apple Silicon Macs (VideoToolbox):**
```bash
python3 generate_reels.py --fast-mac
```

* **Custom input, output, CSV, or font paths:**
```bash
python3 generate_reels.py -i ~/Movies/band_raw -o ~/Desktop/ready_reels -c my_hooks.csv -f fonts/Montserrat-ExtraBold.ttf
```

* **Original orientation only (skip horizontal flip):**
```bash
python3 generate_reels.py --no-invert
```

---

## Step 6: Configure `.env` for Postiz Scheduling

Copy `.env.example` to `.env` (or create `.env` inside `hookreelsgenerator/`) and fill in your credentials:

```env
POSTIZ_BASE_URL=https://api.postiz.com/public/v1
POSTIZ_API_KEY=your_real_api_key_here

IG_INTEGRATION_ID=your-instagram-id
FB_INTEGRATION_ID=your-facebook-id
TIKTOK_INTEGRATION_ID=your-tiktok-id
YT_INTEGRATION_ID=your-youtube-id
```

* To skip a platform (for example, YouTube Shorts), leave its ID blank.
* Instagram videos are submitted as Trial Reels (one MP4 per post; account and API eligibility apply). TikTok receives direct video posts. Facebook receives video posts through Postiz's video publisher; there is no separate Reel flag in its API. YouTube Shorts are classified by YouTube when an uploaded video meets its current eligibility rules; the script does not set a separate Shorts flag.
* To find your integration IDs, query `GET {POSTIZ_BASE_URL}/integrations` with your `Authorization: <API_KEY>` header.
* **Security:** Make sure `.env` is in the root `.gitignore` so you never push your API key to this public repository.

---

## Step 7: Upload & Schedule with Postiz

With your rendered `.mp4` files in `output/` and `.env` configured, run:

```bash
python3 schedule_postiz.py
```

* **Draft mode (default):** `--post-type draft` uploads the videos and creates drafts in Postiz. Review them in Postiz and schedule them there manually; draft mode does not auto-publish them at the requested times.
* **Schedule posts:** To upload the videos and queue them for publication, run:
```bash
python3 schedule_postiz.py --post-type schedule --start-date 2027-01-05
```
The defaults schedule Instagram Trial Reels and TikTok videos twice daily at 17:00 and 23:00 in `Europe/Zurich` local time, starting the next local day if `--start-date` is omitted. These slots target late morning and late afternoon/evening across the Americas. Each day's first video also goes to Facebook; that same video goes to YouTube every other day. Override the timezone and two daily fast-platform times with `--timezone` and `--times`, for example `--timezone Europe/Zurich --times 17:00 23:00`.

The ordering interleaves hook numbers and, within each hook, queues inverted variants before originals to keep matching flips apart. The fastest platforms set the total run length: 100 clips take 50 days, with up to 50 Facebook posts and 25 YouTube Shorts; slower platforms stop when the clip list ends. Running in `schedule` mode creates new scheduled posts; it does not convert drafts from an earlier run.
* **Rate limits:** Postiz defaults to **90 create-post requests/hour** on self-hosted instances (**100/hour** on Cloud). Each video counts as 1 request regardless of how many platforms are attached. If you self-host and want to push 200 videos in one pass, increase the `API_LIMIT` environment variable on your Postiz server.
