import os
from datetime import datetime, timezone
import requests
from commands import execute_role_command

MISSKEY_URL = "https://pokeski.fd-sns.com"
TOKEN = os.environ["ROLE_ADMIN_TOKEN"]
REPLY_TIME_LIMIT_MINUTES = 25

HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

def misskey_post(endpoint, payload):
    payload["i"] = TOKEN
    url = f"{MISSKEY_URL}/api/{endpoint}"
    res = requests.post(url, json=payload, headers=HEADERS, timeout=15)
    if not res.ok:
        print(f"APIエラー [{res.status_code}] {url}: {res.text}")
        res.raise_for_status()
    return res.json() if res.text else {}

def add_reaction(note_id, emoji):
    if not emoji:
        return
    try:
        misskey_post("notes/reactions/create", {
            "noteId": note_id,
            "reaction": emoji
        })
    except Exception as e:
        print(f"リアクション失敗 ({note_id}): {e}")

def check_and_process_commands():
    me = misskey_post("i", {})
    my_id = me["id"]

    my_recent_notes = misskey_post("users/notes", {
        "userId": my_id,
        "limit": 100,
        "includeReplies": True,
        "includeMyRenotes": False
    })
    replied_note_ids = {n["replyId"] for n in my_recent_notes if n.get("replyId")}

    notifications = misskey_post("i/notifications", {
        "limit": 20,
        "includeTypes": ["reply", "mention"]
    })

    if not notifications:
        return

    now = datetime.now(timezone.utc)

    for notif in notifications:
        note = notif.get("note")
        if not note:
            continue

        note_id = note["id"]
        if note_id in replied_note_ids or note.get("userId") == my_id:
            continue

        created_str = note.get("createdAt")
        if created_str:
            created_at = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
            if (now - created_at).total_seconds() / 60 > REPLY_TIME_LIMIT_MINUTES:
                continue

        # 自鯖（https://pokeski.fd-sns.com）のユーザーのみ許可
        sender = note.get("user", {})
        if sender.get("host") is not None:
            continue

        sender_username = sender.get("username", "")
        sender_id = note["userId"]
        files = note.get("files", [])
        is_direct = False
        reaction_emoji = None

        try:
            reply_text, is_direct, reaction_emoji = execute_role_command(
                misskey_post, note.get("text", ""), sender_id, sender_username, files
            )
        except Exception as e:
            reply_text = f"❌ エラーが発生したよ：`{e}`"
            reaction_emoji = "❌"

        if reply_text:
            add_reaction(note_id, reaction_emoji)

            payload = {
                "text": reply_text,
                "replyId": note_id
            }
            if is_direct:
                payload["visibility"] = "specified"
                payload["visibleUserIds"] = [sender_id]
            else:
                payload["visibility"] = "home"

            misskey_post("notes/create", payload)
            replied_note_ids.add(note_id)
            print(f"コマンド実行完了 ({note_id} / direct={is_direct}): {reply_text}")

# bot.py の上部に追加
from announcement_watcher import check_and_post_announcements

# メイン処理内（自分のユーザーID my_id を取得した後）に追加
check_and_post_announcements(API_TOKEN, my_id)


if __name__ == "__main__":
    check_and_process_commands()
