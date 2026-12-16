import os
import re
from datetime import datetime, timezone
import requests

MISSKEY_URL = "https://pokeski.fd-sns.com"
TOKEN = os.environ["ROLE_ADMIN_TOKEN"]
REPLY_TIME_LIMIT_MINUTES = 65

# すべてのロールを特権で編集・削除・他人へ付与できる管理人のユーザー名（@なし）
ADMIN_USERNAMES = ["Choayo1099"]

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

def normalize_color(color_str):
    if not color_str:
        return None
    c = color_str.strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return f"#{c.lower()}"
    return None

def find_role_by_name(role_name):
    roles = misskey_post("admin/roles/list", {})
    for r in roles:
        if r.get("name") == role_name:
            return r
    return None

def is_role_owner(role, sender_username):
    """ロールの作成者本人、または管理人かどうかを判定"""
    if sender_username in ADMIN_USERNAMES:
        return True
    desc = role.get("description") or ""
    return f"作成者: @{sender_username}" in desc

def resolve_user_id(username_str, default_user_id):
    if not username_str:
        return default_user_id, None
    uname = username_str.strip().lstrip("@").split("@")[0]
    try:
        user = misskey_post("users/show", {"username": uname})
        return user["id"], f"@{user['username']}"
    except Exception:
        return None, uname

def execute_role_command(text, sender_id, sender_username):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    cmd_line = ""
    for line in lines:
        stripped = re.sub(r"^(@[a-zA-Z0-9_.-]+(?:@[a-zA-Z0-9_.-]+)?\s*)+", "", line).strip()
        if stripped.startswith("!"):
            cmd_line = stripped
            break

    if not cmd_line:
        return None

    parts = cmd_line.split()
    cmd = parts[0].lower()
    is_admin = sender_username in ADMIN_USERNAMES

    # 1. !create <ロール名> [カラーコード(任意)]
    if cmd == "!create":
        if len(parts) < 2:
            return "使い方：`!create ロール名 [カラーコード]`\n例：`!create ほのおタイプ ff4422`"
        role_name = parts[1]
        if len(role_name) > 30:
            return "ロール名は30文字以内で指定してね！"

        color = normalize_color(parts[2]) if len(parts) >= 3 else "#3b82f6"
        if len(parts) >= 3 and not color:
            return "カラーコードは6桁の16進数で指定してね（例：`ff4422`）"

        if find_role_by_name(role_name):
            return f"ロール「**{role_name}**」はすでに存在しているよ！`!Grant {role_name}` で付けられるよ。"

        misskey_post("admin/roles/create", {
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
        return f"✅ ロール「**{role_name}**」（色：`{color}`）を作成したよ！\n自分に付けるときは `!Grant {role_name}` と送ってね。"

    # 2. !edit <現在のロール名> <新しいロール名> [新しいカラーコード(任意)]
    elif cmd == "!edit":
        if len(parts) < 3:
            return "使い方：`!edit 現在のロール名 新しいロール名 [カラーコード]`"
        old_name = parts[1]
        new_name = parts[2]
        if len(new_name) > 30:
            return "ロール名は30文字以内で指定してね！"
        new_color = normalize_color(parts[3]) if len(parts) >= 4 else None

        role = find_role_by_name(old_name)
        if not role:
            return f"ロール「**{old_name}**」が見つからなかったよ。"
        if role.get("target") != "manual":
            return f"⚠️ 「**{old_name}**」は自動付与ロールのため編集できないよ。"
        if not is_role_owner(role, sender_username):
            return f"⚠️ 「**{old_name}**」は他の人が作成したロールのため編集できないよ。"

        payload = {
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
        }
        misskey_post("admin/roles/update", payload)
        color_msg = f"（色：`{new_color}`）" if new_color else ""
        return f"✏️ ロール「**{old_name}**」を「**{new_name}**」{color_msg}に更新したよ！"

    # 3. !delete <ロール名>
    elif cmd == "!delete":
        if len(parts) < 2:
            return "使い方：`!delete ロール名`"
        role_name = parts[1]
        role = find_role_by_name(role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため削除できないよ。"
        if not is_role_owner(role, sender_username):
            return f"⚠️ 「**{role_name}**」は他の人が作成したロールのため削除できないよ。"

        misskey_post("admin/roles/delete", {"roleId": role["id"]})
        return f"🗑️ ロール「**{role_name}**」を削除したよ。"

    # 4. !Grant <ロール名> [@ユーザー名(管理人のみ他者指定可)]
    elif cmd == "!grant":
        if len(parts) < 2:
            return "使い方：`!Grant ロール名`"
        role_name = parts[1]
        target_uname = parts[2] if (len(parts) >= 3 and is_admin) else None

        role = find_role_by_name(role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため手動付与できないよ。"

        target_id, display_name = resolve_user_id(target_uname, sender_id)
        if not target_id:
            return f"ユーザー「`{display_name}`」が見つからなかったよ。"

        misskey_post("admin/roles/assign", {
            "roleId": role["id"],
            "userId": target_id
        })
        who = display_name if display_name else f"@{sender_username}"
        return f"🎉 {who} にロール「**{role_name}**」を付与したよ！"

    # 5. !Ungrant <ロール名> [@ユーザー名(管理人のみ他者指定可)]
    elif cmd == "!ungrant":
        if len(parts) < 2:
            return "使い方：`!Ungrant ロール名`"
        role_name = parts[1]
        target_uname = parts[2] if (len(parts) >= 3 and is_admin) else None

        role = find_role_by_name(role_name)
        if not role:
            return f"ロール「**{role_name}**」が見つからなかったよ。"
        if role.get("target") != "manual":
            return f"⚠️ 「**{role_name}**」は自動付与ロールのため解除できないよ。"

        target_id, display_name = resolve_user_id(target_uname, sender_id)
        if not target_id:
            return f"ユーザー「`{display_name}`」が見つからなかったよ。"

        misskey_post("admin/roles/unassign", {
            "roleId": role["id"],
            "userId": target_id
        })
        who = display_name if display_name else f"@{sender_username}"
        return f"解除完了：{who} からロール「**{role_name}**」を外したよ。"

    return None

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

        # リモートサーバー（他鯖）からの操作は無視し、自鯖のユーザーのみ許可
        sender = note.get("user", {})
        if sender.get("host") is not None:
            continue

        sender_username = sender.get("username", "")

        try:
            reply_text = execute_role_command(note.get("text", ""), note["userId"], sender_username)
        except Exception as e:
            reply_text = f"❌ エラーが発生したよ：`{e}`"

        if reply_text:
            misskey_post("notes/create", {
                "text": reply_text,
                "replyId": note_id,
                "visibility": "home"
            })
            replied_note_ids.add(note_id)
            print(f"コマンド実行完了 ({note_id}): {reply_text}")

if __name__ == "__main__":
    check_and_process_commands()
