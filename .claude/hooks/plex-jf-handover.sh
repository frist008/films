#!/usr/bin/env bash
# PreToolUse guard (owner, 2026-12-08): «Теперь ты больше никогда не синхронизируешь плекс и джелефин и не отмечаешь там
# ничего просмотренным … удалять из базы или добавлять может только другая сессия плекса и джелефина». Films only reads the
# servers; every write belongs to the session «My: Plex и Jellyfin» (films/handover.py). Blocks, in this project's sessions:
#  - commands that set FILMS_PLEX_JELLYFIN_SESSION (the writers' unlock is that session's, not Films');
#  - the writing commands: `films watched mark | from-jellyfin`, films.plex_fix / films.jellyfin_fix (apply),
#    films.sources.jellyfin_names / jellyfin_posters (write steps);
#  - JS in a browser tab that loads the Jellyfin writers (jellyfin_guard.js, jellyfin_names.js, jellyfin_posters.js) or
#    posts played marks / item edits to Jellyfin.
input=$(cat)
printf '%s' "$input" | python -X utf8 -c '
import json, re, sys
d = json.load(sys.stdin)
tool = d.get("tool_name") or ""
ti = d.get("tool_input") or {}
text = ti.get("command") or ti.get("text") or ""
why = None
if "FILMS_PLEX_JELLYFIN_SESSION" in text:
    why = "снимать защиту записи в Plex и Jellyfin — дело сессии «My: Plex и Jellyfin», не Films"
elif tool in ("Bash", "PowerShell") and re.search(
        r"films\s+watched\s+(mark|from-jellyfin)|films\.(plex_fix|jellyfin_fix)\b|"
        r"films\.sources\.jellyfin_(names|posters)\s+(apply|rebind|set|fix|write|run)", text):
    why = "эта команда пишет в Plex или Jellyfin"
elif tool.endswith("javascript_tool") and re.search(
        r"jellyfin_(guard|names|posters)\.js|__jf(Guard|Names|Posters)|UserPlayedItems|/Items/[^\s\"]+/(Images|RemoteSearch)", text):
    why = "этот скрипт пишет в Jellyfin"
if why:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": why + ". Владелец, 2026-12-08: Plex и Jellyfin целиком у сессии «My: Plex и Jellyfin» — "
        "Films только читает, что лежит на серверах. «Видел X», «снять отметку», названия, постеры, привязки — сообщением этой "
        "сессии (SendMessage «My: Plex и Jellyfin»); что просмотрено — из её базы (скил update-db, шаг 0)."}},
        ensure_ascii=False))
sys.exit(0)
'
exit 0
