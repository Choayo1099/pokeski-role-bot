import os
import requests

INSTANCE_URL = "https://pokeski.fd-sns.com/"

def get_token():
    for key in ["MISSKEY_TOKEN", "TOKEN", "API_TOKEN", "BOT_TOKEN"]:
        val = os.environ.get(key)
        if val:
            return val
    return None

def post_request(endpoint, payload):
    url = f"{INSTANCE_URL}/api/{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    res = requests.post(url, json=payload, headers=headers, timeout=30)
    res.raise_for_status()
    return res.json()

def check_and_post_announcements():
    api_token = get_token()
    if not api_token:
        print("お知らせ監視スキップ: APIトークンが見つかりません。")
        return

    try:
        me = post_request("i", {"i": api_token})
        my_id = me["id"]
    except Exception as e:
        print(f"自分の情報取得エラー: {e}")
        return

    try:
        announcements = post_request("announcements", {
            "i": api_token,
            "limit": 10,
            "withUnreads": False
        })
    except Exception as e:
        print(f"お知らせ取得エラー: {e}")
        return

    if not announcements:
        return

    try:
        my_notes = post_request("users/notes", {
            "i": api_token,
            "userId": my_id,
            "limit": 100,
            "includeReplies": False,
            "includeMyRenotes": False
        })
    except Exception as e:
        print(f"投稿履歴取得エラー: {e}")
        return

    posted_texts = [n.get("text") or "" for n in my_notes]

    for ann in reversed(announcements):
        title = (ann.get("title") or "").strip()
        text = (ann.get("text") or "").strip()
        if not title and not text:
            continue

        header = f"【サーバーお知らせ】{title}" if title else "【サーバーお知らせ】"
        check_key = header if title else text[:30]
        if any(check_key in p for p in posted_texts):
            continue

        note_body = f"{header}\n\n{text}".strip()
        if len(note_body) > 3000:
            note_body = note_body[:2990] + "\n…"

        try:
            post_request("notes/create", {
                "i": api_token,
                "visibility": "public",
                "text": note_body
            })
            print(f"お知らせ自動投稿完了: {title}")
        except Exception as e:
            print(f"お知らせ投稿エラー ({title}): {e}")
