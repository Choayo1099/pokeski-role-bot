def check_and_post_announcements(misskey_post, my_recent_notes):
    try:
        announcements = misskey_post("announcements", {
            "limit": 10,
            "withUnreads": False
        })
    except Exception as e:
        print(f"お知らせ取得エラー: {e}")
        return

    if not announcements:
        return

    # 返信ではない通常投稿から過去のお知らせ投稿をチェック
    posted_texts = [
        n.get("text") or ""
        for n in my_recent_notes
        if not n.get("replyId")
    ]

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
            misskey_post("notes/create", {
                "visibility": "public",
                "text": note_body
            })
            print(f"お知らせ自動投稿完了: {title}")
        except Exception as e:
            print(f"お知らせ投稿エラー ({title}): {e}")
