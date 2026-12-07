#!/usr/bin/env bash
# PreToolUse guard on Bash/PowerShell (owner, 2026-10-25: «Почему без отметки в Plex?», «Баг скила, чтобы ты не забыл про
# Plex», «И про Google TV и фильмы же ещё нельзя забывать»): the owner's «видел» never goes into the DB by hand-written SQL.
# It goes through films.watched (mark / mark_series): DB + Plex (plex_guard: never re-marks) + Google TV queue for films.
input=$(cat)
printf '%s' "$input" | python -X utf8 -c '
import json, re, sys
d = json.load(sys.stdin)
cmd = (d.get("tool_input") or {}).get("command") or ""
if re.search(r"insert\s+(or\s+\w+\s+)?into\s+watched\b", cmd, re.I) and "manual_partial" not in cmd:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "«Видел» владельца — не SQL вручную (владелец, 2026-10-25). С 2026-12-08 Plex и Jellyfin "
        "отмечает только сессия «My: Plex и Jellyfin»: переслать ей (скил mark-watched), потом `python -X utf8 -m films.shop_seen sync` "
        "— её база → база на компьютере."}},
        ensure_ascii=False))
sys.exit(0)
'
exit 0
