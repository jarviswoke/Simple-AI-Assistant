import os
import json
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

CHAT_FOLDER = os.getenv("CHAT_FOLDER")

def save_chat(path, messages):
    os.makedirs(CHAT_FOLDER, exist_ok=True)

    # Create a filename for a brand-new chat
    if path is None:
        filename = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
        path = os.path.join(CHAT_FOLDER, f"{filename}.json")

    data = {
        "title": messages[0]["content"][:40] if messages else "(untitled)",
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "messages": messages,
    }

    # Write to a temporary file, then replace the original
    tmp_path = path + ".tmp"

    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    os.replace(tmp_path, path)

    return path


# Load one chat
# Return None if file is missing, broken or invalid
def load_chat(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return None

        if not isinstance(data.get("messages"), list):
            return None

        return data

    except (OSError, json.JSONDecodeError):
        return None


# List saved chats, most recently updated first
def list_chats():
    if not os.path.exists(CHAT_FOLDER):
        return []

    chats = []

    for chat_file_name in os.listdir(CHAT_FOLDER):

        if not chat_file_name.endswith(".json"):
            continue

        path = os.path.join(CHAT_FOLDER, chat_file_name)
        data = load_chat(path)

        if data is None:
            print(f"Skipped unreadable chat file: {chat_file_name}")
            continue

        chats.append({
            "path": path,
            "title": data.get("title", "(untitled)"),
            "updated": data.get("updated", ""),
            "count": len(data.get("messages", [])),
        })

    chats.sort(key=lambda c: c["updated"], reverse=True)

    return chats


# Delete a saved chat
def delete_chat(path):
    if not path or not os.path.exists(path):
        return False

    chat_folder = os.path.realpath(CHAT_FOLDER)
    chat_path = os.path.realpath(path)

    try:
        common_path = os.path.commonpath([chat_folder, chat_path])
    except ValueError:
        return False

    # Only allow deletion of JSON files inside CHAT_FOLDER
    if os.path.normcase(common_path) != os.path.normcase(chat_folder):
        return False

    if not chat_path.lower().endswith(".json"):
        return False

    if not os.path.isfile(chat_path):
        return False

    os.remove(chat_path)

    return True
