#!/usr/bin/env bash
# Mafia Arena — generate a game and open the abeto-style visual novel.
# Reads tokens from .env (via run.py). Usage: ./start.sh [config]
set -euo pipefail
cd "$(dirname "$0")"

CONFIG="${1:-configs/scene_castle.json}"

# Warn (don't fail) if the .env still has empty tokens.
if ! grep -q '^REPLICATE_API_TOKEN=.\+' .env 2>/dev/null; then
  echo "⚠️  REPLICATE_API_TOKEN is empty in .env — portraits will fall back to DiceBear avatars."
fi
if ! grep -q '^GITHUB_TOKEN=.\+' .env 2>/dev/null; then
  echo "⚠️  GITHUB_TOKEN is empty in .env — players will use the offline mock (no real LLM calls)."
  echo "    (To preview art without live models, that's fine.)"
fi

echo "▶  Running $CONFIG …"
python3 run.py play "$CONFIG" --vn --scene

# open the newest visual-novel file
NEWEST_VN="$(ls -t logs/*_vn.html | head -1)"
echo "✨ Opening $NEWEST_VN"
open "$NEWEST_VN"
