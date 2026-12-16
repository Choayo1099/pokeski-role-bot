import re

ADMIN_USERNAMES = ["Choayo1099"]

def normalize_color(color_str):
    if not color_str:
        return None
    c = color_str.strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return f"#{c.lower()}"
    return None

def find_role_by_name(api_func, role_name):
    roles = api_func("admin/roles/list", {})
    for r in roles:
        if r.get("name") == role_name:
            return r
    return None

def is_role_owner(role, sender_username):
    if sender_username in ADMIN_USERNAMES:
        return True
    desc = role.get("description") or ""
    return f"作成者: @{sender_username}" in desc

def resolve_user_id(api_func, username_str, default_user_id):
    if not username_str:
        return default_user_id, None
    uname = username_str.strip().lstrip("@").split("@")[0]
    try:
        user = api_func("users/show", {"username": uname})
        return user["id"], f"@{user['username']}"
    except Exception:
        return None, uname

def execute_role_command(api_func, text, sender_id, sender_username, files=None):
    """(返信テキスト, ダイレクト投稿フラグ, 付けるリアクション絵文字) を返す"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    cmd_line = ""
    for line in lines:
        stripped = re.sub(r"^(@[a-zA-Z0-9_.-]+(?:@[a-zA-Z0-9_.-]+)?\s*)+", "", line).strip()
        if stripped.startswith("!"):
            cmd_line = stripped
            break

    if not cmd_line:
        return None, False, None

    parts = cmd_line.split()
    cmd = parts[0].lower()
    is_admin = sender_username in ADMIN_USERNAMES

    # 1. !create <ロール名> [カラーコード]
    if cmd == "!create":
        if len(parts) < 2:
            return "使い方：`!create ロール名 [カラーコード]`\n例：`!create ほのおタイプ ff4422`", False, "❌"
        role_name = parts[1]
        if len(role_name) > 30:
            return "ロール名は30文字以内で指定してね！", False, "❌"
        color = normalize_color(parts[2]) if len(parts) >= 3 else "#3b82f6"
        if len(parts) >= 3 and not color:
            return "カラーコードは6桁の16進数で指定してね（例：`ff4422`）", False, "❌"
        if find_role_by_name(api_func, role_name):
            return f"ロール「**{role_name}**」はすでにあるよ！`!Grant {role_name}` で付けられるよ。", False, "⚠️"

        api_func("admin/roles/create", {
            "name": role_name,
            "description": f"作成者: @{sender_username}",
            "color": color,
            "iconUrl": None,
            "target": "manual",
            "condFormula": {},
            "isPublic": True,
            "isModerator": False,
            "isAdministrator": False,
            "isExplorable": True,
            "asBadge": True,
            "canEditMembersByModerator": True,
            "policies": {}
        })
        return f"✅ ロール「**{role_name}**」（色：`{color}`）を作成したよ！\n`!Grant {role_name}` で自分に付けられるよ。", False, "✅"

    # 2. !edit <現在のロール名> <新しいロール名> [カラーコード]
    elif cmd == "!edit":
        if len(parts) < 3:
            return "使い方：`!edit 現在のロール名 新しいロール名 [カラーコード]`", False, "❌"
        old_name, new_name = parts[1], parts[2]
        if len(new_name) > 30:
            return "ロール名は30文字以内で指定してね！", False, "❌"
        new_color = normalize_color(parts[3]) if len(parts) >= 4 else None

        role = find_role_by_name(api_func, old_name)
        if not role:
            return f"ロール「**{old_name}**」が見つからなかったよ。", False, "❌"
        if role.get("target") != "manual":
            return f"⚠️ 「**{old_name}**」は自動付与ロールのため編集できないよ。", False, "⚠️"
        if not is_role_owner(role, sender_username):
            return f"⚠️ 「**{old_name}**」は他の人が作成したロールのため編集できないよ。", False, "⚠️"

        api_func("admin/roles/update", {
            "roleId": role["id"],
            "name": new_name,
            "description": role.get("description") or f"作成者: @{sender_username}",
            "color": new_color if new_color else role.get("color"),
            "iconUrl": role.get("iconUrl"),
            "target": "manual",
            "condFormula": {},
            "isPublic": role.get("isPublic", True),
            "isModerator": role.get("isModerator", False),
            "isAdministrator": role.get("isAdministrator", False),
            "isExplorable": role.get("isExplorable", True),
            "asBadge": role.get("asBadge", True),
            "canEditMembersByModerator": role.get("canEditMembersByModerator", True),
            "policies": role.get("policies", {})
        })
        color_msg = f"（色：`{new_color}`）" if new_color else ""
        return f"✏️ ロール「**{old_name}**」を「**{new_name}**」{color_msg}に更新したよ！", False, "✅"

    # 3. !delete <ロール名>
    elif cmd == "!delete":
        if len(parts) < 2:
            return "使い方：`!delete ロール名`", False, "❌"
        role_name = parts[1]
        role = find_role_by_name(api_func, role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。", False, "❌"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため削除できないよ。", False, "⚠️"
        if not is_role_owner(role, sender_username):
            return f"⚠️ 「**{role_name}**」は他の人が作成したロールのため削除できないよ。", False, "⚠️"

        api_func("admin/roles/delete", {"roleId": role["id"]})
        return f"🗑️ ロール「**{role_name}**」を削除したよ。", False, "✅"

    # 4. !Grant <ロール名>
    elif cmd == "!grant":
        if len(parts) < 2:
            return "使い方：`!Grant ロール名`", False, "❌"
        role_name = parts[1]
        target_uname = parts[2] if (len(parts) >= 3 and is_admin) else None
        role = find_role_by_name(api_func, role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。", False, "❌"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため手動付与できないよ。", False, "⚠️"

        target_id, display_name = resolve_user_id(api_func, target_uname, sender_id)
        if not target_id:
            return f"ユーザー「`{display_name}`」が見つからなかったよ。", False, "❌"

        api_func("admin/roles/assign", {"roleId": role["id"], "userId": target_id})
        who = display_name if display_name else f"@{sender_username}"
        return f"🎉 {who} にロール「**{role_name}**」を付与したよ！", False, "✅"

    # 5. !Ungrant <ロール名>
    elif cmd == "!ungrant":
        if len(parts) < 2:
            return "使い方：`!Ungrant ロール名`", False, "❌"
        role_name = parts[1]
        target_uname = parts[2] if (len(parts) >= 3 and is_admin) else None
        role = find_role_by_name(api_func, role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。", False, "❌"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため解除できないよ。", False, "⚠️"

        target_id, display_name = resolve_user_id(api_func, target_uname, sender_id)
        if not target_id:
            return f"ユーザー「`{display_name}`」が見つからなかったよ。", False, "❌"

        api_func("admin/roles/unassign", {"roleId": role["id"], "userId": target_id})
        who = display_name if display_name else f"@{sender_username}"
        return f"解除完了：{who} からロール「**{role_name}**」を外したよ。", False, "✅"

    # 6. !invite（ダイレクト返信で招待コード発行）
    elif cmd == "!invite":
        res = api_func("admin/invite/create", {"count": 1})
        code = res[0].get("code", "") if (isinstance(res, list) and res) else (res.get("code", "") if isinstance(res, dict) else "")
        if not code:
            return "❌ 招待コードの取得に失敗したよ。", True, "❌"

        msg = (
            f"🎫 @{sender_username} 専用の招待コードを発行したよ！\n"
            f"（この返信はあなたにしか見えていません）\n\n"
            f"招待コード：\n`{code}`\n\n"
            f"招待したいお友達に渡してあげてね！"
        )
        return msg, True, "🎫"

    # 7. !emoji <絵文字名> [カテゴリ名(任意)]（画像添付でカスタム絵文字追加）
    elif cmd == "!emoji":
        if len(parts) < 2:
            return "使い方：画像を添付して `!emoji 絵文字名 [カテゴリ]` と送ってね！\n（例：`!emoji pikachu_love`）", False, "❌"
        emoji_name = parts[1].strip(":")
        if not re.fullmatch(r"[a-zA-Z0-9_]{1,50}", emoji_name):
            return "絵文字名は **半角英数字とアンダーバー（`_`）のみ** で指定してね！", False, "❌"
        if not files:
            return "カスタム絵文字にしたい**画像ファイルを1枚添付**してから送ってね！", False, "❌"

        category = parts[2] if len(parts) >= 3 else "ユーザー追加"
        file_id = files[0]["id"]

        api_func("admin/emoji/add", {
            "name": emoji_name,
            "fileId": file_id,
            "category": category,
            "aliases": [sender_username],
            "license": f"Added by @{sender_username}",
            "isSensitive": False,
            "localOnly": False,
            "roleIdsThatCanBeUsedThisEmojiAsReaction": []
        })
        return f"✨ カスタム絵文字 `:{emoji_name}:` （:{emoji_name}:）をサーバーに追加したよ！", False, f":{emoji_name}:"

    return None, False, None
