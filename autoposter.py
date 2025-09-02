import os
import time
import random
import itertools
import logging
from collections import deque, defaultdict
import praw
import prawcore

# ================== SETTINGS ==================
reddit = praw.Reddit(
    client_id="your_client_id",
    client_secret="your_client_secret",
    username="your_username",
    password="your_password",
    user_agent="your_user_agent"
)

FOLDERS = ["A", "H", "P"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DELAY_RANGE = (5, 15)  # seconds between posts
IMAGE_EXT = (".jpg", ".jpeg", ".png")
SKIP_EXT = (".gif", ".mp4", ".mov")  # skipped file types

profile = reddit.subreddit(f"u_{reddit.user.me().name}")
me = reddit.user.me()

# ================== LOGGING ==================
logging.basicConfig(
    filename="autoposter.log",
    filemode="a",
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
    encoding="utf-8"
)

def log_print(message, level="info", color=None):
    """Log to file + console with optional color."""
    getattr(logging, level)(message)
    if color:
        codes = {"red": "91", "green": "92", "yellow": "93", "cyan": "96"}
        message = f"\033[{codes[color]}m{message}\033[0m"
    print(message)

# ================== QUEUES ==================
folder_files = {folder: deque() for folder in FOLDERS}

def refill_folder(folder: str):
    """Refills queue with files from a folder (sequentially)."""
    folder_path = os.path.join(BASE_DIR, folder)
    if not os.path.isdir(folder_path):
        log_print(f"⚠ Folder {folder} does not exist.", "warning", "yellow")
        return
    files = [f for f in sorted(os.listdir(folder_path))
             if f.lower().endswith(IMAGE_EXT + SKIP_EXT)]
    folder_files[folder] = deque(files)

def get_next_file(folder: str):
    """Gets next file from queue, refills if needed."""
    if not folder_files[folder]:
        refill_folder(folder)
    return folder_files[folder].popleft() if folder_files[folder] else None

# ================== DUPLICATES ==================
def already_posted(title: str, limit=500) -> bool:
    """Checks if a post with the same title was already submitted."""
    try:
        for sub in me.submissions.new(limit=limit):
            if sub.title == title:
                return True
    except Exception as e:
        log_print(f"⚠ Error checking posts: {e}", "error", "red")
    return False

def cleanup_duplicates(limit=500, keep="oldest"):
    """Finds and removes duplicate posts."""
    seen = defaultdict(list)
    try:
        submissions = list(me.submissions.new(limit=limit))
    except Exception as e:
        log_print(f"⚠ Failed to fetch posts: {e}", "error", "red")
        return

    for sub in submissions:
        seen[sub.title].append(sub)

    for title, posts in seen.items():
        if len(posts) > 1:
            posts.sort(key=lambda x: x.created_utc)
            keeper, dups = (posts[0], posts[1:]) if keep == "oldest" else (posts[-1], posts[:-1])

            log_print(f"🔁 Duplicates found for: {title} ({len(posts)})", "warning", "yellow")
            log_print(f"   ✅ KEEP: https://reddit.com{keeper.permalink}", "info", "green")

            for dup in dups:
                try:
                    dup.delete()
                    log_print(f"   ❌ Deleted: https://reddit.com{dup.permalink}", "info", "red")
                except Exception as e:
                    log_print(f"   ⚠ Failed to delete: {e}", "error", "red")

# ================== POSTING ==================
def post_file(folder: str, filename: str, retries: int = 5):
    """Posts an image (skips videos/gifs)."""
    filepath = os.path.join(BASE_DIR, folder, filename)
    title = f"{folder} {os.path.splitext(filename)[0]}"

    if filepath.lower().endswith(SKIP_EXT):
        log_print(f"⏩ Skipping {filename} (gif/video)", "info", "yellow")
        return False

    if already_posted(title):
        log_print(f"⏩ Already posted: {title}", "info", "yellow")
        return False

    attempt = 1
    while attempt <= retries:
        try:
            profile.submit_image(title=title, image_path=filepath)
            log_print(f"✅ Posted: {title}", "info", "green")
            return True

        except prawcore.exceptions.RequestException:
            log_print(f"🌐 No internet. Waiting 20s and retrying...", "warning", "yellow")
            time.sleep(20)
            continue

        except Exception as e:
            log_print(f"❌ Error posting {filename}, attempt {attempt}/{retries}: {e}", "error", "red")
            attempt += 1
            time.sleep(10)

    log_print(f"⛔ Failed to post {filename} after {retries} attempts.", "error", "red")
    return False

# ================== MAIN LOOP ==================
log_print("🚀 Starting autoposter...\n", "info", "cyan")

try:
    for folder in itertools.cycle(FOLDERS):
        file = get_next_file(folder)
        if not file:
            continue

        if post_file(folder, file):
            cleanup_duplicates(limit=300, keep="oldest")
            delay = random.randint(*DELAY_RANGE)
            log_print(f"⏳ Waiting {delay} seconds...\n", "info", "cyan")
            time.sleep(delay)

except KeyboardInterrupt:
    log_print("⏹ Stopped manually.", "info", "yellow")
