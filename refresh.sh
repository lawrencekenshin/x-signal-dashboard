#!/bin/bash
# Rebuild data.json. If X_BEARER_TOKEN is set, pull fresh posts first; otherwise rebuild from raw/*.json.
cd "$(dirname "$0")"
if [ -n "$X_BEARER_TOKEN" ]; then python3 fetch_live.py; else python3 build.py; fi
echo "Done. Reload http://localhost:${PORT:-8788}"
