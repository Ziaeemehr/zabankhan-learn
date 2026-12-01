#!/usr/bin/env bash
# Overnight deck-audio run: retries until every clip exists; survives a closed terminal.
#   nohup setsid tools/run_deck_audio.sh > ~/deck-audio.log 2>&1 &
# Extra args (e.g. --limit 3) pass through to synth_deck_audio.py.
set -u
cd "$(dirname "$0")/.."
export PATH="$HOME/envs/xtts/bin:$PATH" COQUI_TOS_AGREED=1 PYTHONUNBUFFERED=1
DECKS="${DECKS:-../zabankhan-dict/packs/fr/dataset/decks}"
OUT="${OUT:-audio/fr/decks}"
# Keep the machine awake if allowed; "sleep" inhibition needs polkit rights a background job may lack.
INHIBIT=()
systemd-inhibit --what=idle --who=deck-audio --why=test true 2>/dev/null &&
  INHIBIT=(systemd-inhibit --what=idle --who=deck-audio --why="XTTS deck audio")
for attempt in 1 2 3 4 5 6 7 8; do
  echo "=== attempt $attempt $(date)"
  if "${INHIBIT[@]}" python tools/synth_deck_audio.py "$DECKS" "$OUT" "$@"; then
    echo "=== ALL DONE $(date)"; exit 0
  fi
  sleep 30
done
echo "=== GAVE UP $(date)"; exit 1
