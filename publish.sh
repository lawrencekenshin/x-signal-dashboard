#!/bin/bash
# Push current dashboard data to the public GitHub Pages site.
# .gitignore already excludes *.bak, *.log, server.log, and _incoming/.
set -euo pipefail
cd "$(dirname "$0")"
git add -A
if git diff --cached --quiet; then
  echo "No changes to publish."
  exit 0
fi
TS=$(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M')
git -c user.name=lawrencekenshin -c user.email=332507008+lawrencekenshin@users.noreply.github.com   commit -m "data refresh ${TS} Taipei"
git push
echo "Published. Live at https://lawrencekenshin.github.io/x-signal-dashboard/"
