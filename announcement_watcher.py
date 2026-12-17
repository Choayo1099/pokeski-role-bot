import requests

INSTANCE_URL = "https://pokeski.fd-sns.com"

def post_request(endpoint, payload):
    url = f"{INSTANCE_URL}/api/{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    res = requests.post(url, json=payload, headers=headers, timeout=30)
    res.raise_for_status()
    return res.json()

def check_and_post_announcements(api_token, my_id):
    try:
        # サーバーのお知らせ一覧を取得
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
        # マホイップbot自身の直近100件のノートを取得して重複チェック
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

    # 古い順にチェックして未投稿のお知らせを投稿
    for ann in reversed(announcements):
        title = (ann.get("title") or "").strip()
        text = (ann.get("text") or "").strip()
        if not title and not text:
            continue

        header = f"【サーバーお知らせ】{title}" if title else "【サーバーお知らせ】"
        # すでに同じヘッダー（または本文冒頭）を投稿済みならスキップ
        check_key = header if title else text[:30]
        if any(check_key in p for p in posted_texts):
            continue

        note_body = f"{header}\n\n{text}".strip()
        # Misskeyの文字数上限対策（安全のため3000文字以内に収める）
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
