import os
from collections import defaultdict
import praw

# ================== SETTINGS ==================
CLIENT_ID = "your_client_id"
CLIENT_SECRET = "your_client_secret"
USERNAME = "your_username"
PASSWORD = "your_password"
USER_AGENT = "your_user_agent"

FOLDERS = ["A", "H", "P"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

IMAGE_EXT = (".jpg", ".jpeg", ".png")
VIDEO_EXT = (".gif", ".mp4", ".mov")

# Report files
DUP_FILE = "duplicates.txt"
UNPUBLISHED_FILE = "unpublished.txt"

# ================== LOGIN ==================
reddit = praw.Reddit(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    username=USERNAME,
    password=PASSWORD,
    user_agent=USER_AGENT
)
me = reddit.user.me()

# ================== HELPERS ==================
def color(text, code):
    """ANSI colors for console output."""
    return f"\033[{code}m{text}\033[0m"

def safe_get_submissions(limit):
    """Safely fetch user submissions."""
    try:
        return list(me.submissions.new(limit=limit))
    except Exception as e:
        print(color(f"⚠ Failed to fetch posts: {e}", "91"))
        return []

# ================== FUNCTIONS ==================
def find_and_save_duplicates(limit=500, keep="oldest"):
    """
    Finds duplicate posts and saves them to DUP_FILE.
    keep="oldest" → keep the oldest, keep="newest" → keep the newest.
    """
    if keep not in {"oldest", "newest"}:
        keep = "oldest"

    submissions = safe_get_submissions(limit)
    seen = defaultdict(list)
    for sub in submissions:
        seen[sub.title].append(sub)

    duplicates = []
    with open(DUP_FILE, "w", encoding="utf-8") as f:
        f.write("===== DUPLICATES REPORT =====\n")
        for title, posts in sorted(seen.items(), key=lambda x: x[0].lower()):
            if len(posts) > 1:
                posts.sort(key=lambda x: x.created_utc)
                keeper, dups = (posts[0], posts[1:]) if keep == "oldest" else (posts[-1], posts[:-1])

                f.write(f"\n🔁 {title} ({len(posts)} items)\n")
                f.write(f"   ✅ KEEP   : https://reddit.com{keeper.permalink}\n")
                print(color(f"\n🔁 {title} ({len(posts)} items)", "96"))
                print(color(f"   ✅ KEEP   : https://reddit.com{keeper.permalink}", "92"))

                for dup in dups:
                    f.write(f"   ❌ DELETE : https://reddit.com{dup.permalink}\n")
                    duplicates.append((title, dup.permalink, dup.id))
                    print(color(f"   ❌ DELETE : https://reddit.com{dup.permalink}", "91"))

        f.write(f"\n===== Total duplicates: {len(duplicates)} =====\n")

    print(f"\n📄 Duplicates saved to {DUP_FILE} (total {len(duplicates)})")
    return duplicates


def delete_duplicates(duplicates):
    """Deletes duplicates from the account."""
    count = 0
    for title, link, dup_id in duplicates:
        try:
            reddit.submission(id=dup_id).delete()
            print(color(f"❌ Deleted: {title} | https://reddit.com{link}", "91"))
            count += 1
        except Exception as e:
            print(color(f"⚠ Error deleting {dup_id}: {e}", "93"))
    print(color(f"\n🚮 Deleted {count} duplicate(s).", "95"))

def check_unpublished_files(limit=100000000):
    """
    Checks which files from local folders have not been published yet.
    Saves results to UNPUBLISHED_FILE grouped by folder with full paths.
    """
    submissions = safe_get_submissions(limit)
    posted_titles = {sub.title for sub in submissions}

    all_files = []
    for folder in FOLDERS:
        folder_path = os.path.join(BASE_DIR, folder)
        if not os.path.isdir(folder_path):
            continue
        for f in os.listdir(folder_path):
            if f.lower().endswith(IMAGE_EXT + VIDEO_EXT):
                title = f"{folder} {os.path.splitext(f)[0]}"
                all_files.append((folder, f, title))

    unpublished = [(folder, f) for folder, f, title in all_files if title not in posted_titles]

    if unpublished:
        grouped = defaultdict(list)
        for folder, f in unpublished:
            grouped[folder].append(f)

        with open(UNPUBLISHED_FILE, "w", encoding="utf-8") as f:
            f.write("===== UNPUBLISHED FILES =====\n")
            for folder in sorted(grouped.keys()):
                f.write(f"\n📂 {folder} ({len(grouped[folder])} files)\n")
                for filename in sorted(grouped[folder]):
                    full_path = os.path.join(BASE_DIR, folder, filename)
                    f.write(f"   {filename} | {full_path}\n")
            f.write(f"\n===== Total unpublished: {len(unpublished)} =====\n")

        print(f"📄 Unpublished files saved to {UNPUBLISHED_FILE} (total {len(unpublished)})")
    else:
        print(color("✅ All files from folders are already published!", "92"))

# ================== MAIN LOGIC ==================
if __name__ == "__main__":
    print(color("🚀 Starting check...", "94"))

    # 1. Find duplicates
    dups = find_and_save_duplicates(limit=500000000, keep="oldest")

    # 2. Confirm deletion
    if dups:
        choice = input("\n❓ Do you want to delete all duplicates? (y/n): ").strip().lower()
        if choice == "y":
            delete_duplicates(dups)
        else:
            print("⏩ Deletion canceled.")

    # 3. Check unpublished files
    check_unpublished_files(limit=1000000000)

    print(color("\n🏁 Done!", "94"))
