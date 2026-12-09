#!/usr/bin/env bash
# Overnight deck-image run: retries until every image exists; survives a closed terminal.
#   nohup setsid tools/run_deck_images.sh > ~/deck-images.log 2>&1 &
# Extra args (e.g. --limit 3) pass through to gen_deck_images.py.
# Phase 1 runs Gemma 4 on llama-server for the scene prompts, then stops it so FLUX gets the GPU.
set -u
cd "$(dirname "$0")/.."
export PATH="$HOME/envs/imggen/bin:$PATH" PYTHONUNBUFFERED=1
DECKS="${DECKS:-packs/fr/dataset/decks}"
OUT="${OUT:-images/fr/decks}"
LLAMA="${LLAMA:-$HOME/.local/opt/llama.cpp/llama-b11925/llama-server}"
GGUF="${GGUF:-$(ls "$HOME"/.cache/huggingface/hub/models--ggml-org--gemma-4-26B-A4B-it-GGUF/snapshots/*/gemma-4-26B-A4B-it-Q4_0.gguf | head -1)}"
export LLM_URL="http://localhost:8091/v1/chat/completions"
INHIBIT=()
systemd-inhibit --what=idle --who=deck-images --why=test true 2>/dev/null &&
  INHIBIT=(systemd-inhibit --what=idle --who=deck-images --why="FLUX deck images")

# MoE model is 14 GB: --n-cpu-moe keeps some expert layers on the CPU so it fits 12 GB VRAM.
"$LLAMA" -m "$GGUF" --port 8091 -ngl 99 --n-cpu-moe 12 -c 4096 --jinja > "$OUT.llama.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT
for i in $(seq 1 100); do curl -sf localhost:8091/health >/dev/null && break; sleep 3; done
for attempt in 1 2; do  # prompts are cached: the second pass only retries failed cards
  echo "=== prompts attempt $attempt $(date)"
  "${INHIBIT[@]}" python tools/gen_deck_images.py "$DECKS" "$OUT" --phase prompts "$@" | grep --line-buffered -v "^manifest"
done
kill $SERVER; wait $SERVER 2>/dev/null

for attempt in 1 2 3 4 5 6 7 8; do
  echo "=== images attempt $attempt $(date)"
  if "${INHIBIT[@]}" python tools/gen_deck_images.py "$DECKS" "$OUT" --phase images "$@"; then
    echo "=== ALL DONE $(date)"; exit 0
  fi
  sleep 30
done
echo "=== GAVE UP $(date)"; exit 1
