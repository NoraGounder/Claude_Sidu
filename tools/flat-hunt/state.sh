#!/usr/bin/env bash
# Keep the pipeline's private state in a private git repo, never in this public one:
# profile.local.yaml, the listings database (as text) and the latest digest and drafts.
#
#   ./state.sh load            pull the private repo, take its profile, restore the database if this machine
#                              has none (fresh cloud container) and apply the laptop's send log (sent.jsonl)
#   ./state.sh save "message"  export the database and outputs, commit and push
#
# FLATHUNT_STATE_REPO: path of the private repo's checkout (default /workspace/flat-hunt-data)
# FLATHUNT_STATE_URL:  clone URL, used only when that checkout is missing
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="${FLATHUNT_STATE_REPO:-/workspace/flat-hunt-data}"
cd "$HERE"

ensure_checkout() {
  if [ ! -d "$STATE/.git" ]; then
    if [ -z "${FLATHUNT_STATE_URL:-}" ]; then
      echo "state: no checkout at $STATE and FLATHUNT_STATE_URL is not set" >&2
      exit 2
    fi
    git clone --depth 1 "$FLATHUNT_STATE_URL" "$STATE"
  fi
  if git -C "$STATE" rev-parse -q --verify HEAD >/dev/null; then
    git -C "$STATE" pull -q --ff-only || echo "state: pull failed, using the local checkout" >&2
  fi
}

case "${1:-}" in
  load)
    ensure_checkout
    # the private repo is the source of truth for the profile: the laptop session may update it (phone number)
    if [ -f "$STATE/profile.local.yaml" ] && ! cmp -s "$STATE/profile.local.yaml" profile.local.yaml; then
      cp "$STATE/profile.local.yaml" profile.local.yaml
      echo "state: profile updated from the private repo"
    fi
    if [ ! -f data/flathunt.db ] && [ -f "$STATE/state/listings.jsonl" ]; then
      mkdir -p data
      python3 -m flathunt state import "$STATE/state"
    fi
    # listings the laptop session found in Sid's browser (ImmoScout24): load them before the send log
    if [ -f "$STATE/found.jsonl" ] && [ -f data/flathunt.db ]; then
      python3 -m flathunt found "$STATE/found.jsonl"
    fi
    # what the laptop session sent and heard back: contacted, replied, viewing ...
    if [ -f "$STATE/sent.jsonl" ] && [ -f data/flathunt.db ]; then
      python3 -m flathunt sent "$STATE/sent.jsonl"
    fi
    ;;
  save)
    ensure_checkout
    python3 -m flathunt state export "$STATE/state"
    [ -f profile.local.yaml ] && cp profile.local.yaml "$STATE/profile.local.yaml"
    mkdir -p "$STATE/out/digests"
    for f in out/latest.md out/latest.json out/outreach.md; do [ -f "$f" ] && cp "$f" "$STATE/out/"; done
    [ -f profile.local.yaml ] && python3 -m flathunt messages "$STATE/out/messages.md" >/dev/null
    if [ -d out/drafts ]; then rm -rf "$STATE/out/drafts" && cp -r out/drafts "$STATE/out/drafts"; fi
    find out -maxdepth 1 -name 'digest-*.md' -mtime -3 -exec cp {} "$STATE/out/digests/" \;
    cd "$STATE"
    git add -A
    if git diff --cached --quiet; then
      echo "state: nothing changed"
      exit 0
    fi
    git commit -q -m "${2:-flat-hunt run $(date -u +%Y-%m-%dT%H:%MZ)}" \
      -m "${FLATHUNT_COMMIT_TRAILER:-Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>}"
    git branch -M main
    for i in 1 2 3 4; do
      git -c push.negotiate=true push -q -u origin main && break
      # the laptop session may have pushed sent.jsonl meanwhile: take it in and try again
      git pull -q --rebase origin main || { git rebase --abort 2>/dev/null; true; }
      sleep $((2 ** i))
    done
    echo "state: saved to $(git remote get-url origin | sed 's#.*/##')"
    ;;
  *)
    echo "usage: $0 load | save [message]" >&2
    exit 1
    ;;
esac
