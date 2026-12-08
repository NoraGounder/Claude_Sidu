#!/usr/bin/env bash
# One scheduled run: load private state, scrape + enrich + score + draft, save state.
# Extra arguments go to `python3 -m flathunt run` (e.g. --facebook-json data/fb_latest.json).
# Never sends a message to anyone: replies are drafts for you to send.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
python3 -c "import bs4, lxml, requests, yaml" 2>/dev/null || pip install -q -r requirements.txt
./state.sh load
python3 -m flathunt run --drafts 5 "$@"
./state.sh save "flat-hunt run $(date -u +%Y-%m-%dT%H:%MZ)"
