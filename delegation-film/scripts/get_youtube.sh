#!/usr/bin/env bash
# Downloads every link in youtube.txt at the best quality up to 4K, as MP4.
# Run on your Mac from the delegation-film folder:  bash scripts/get_youtube.sh
# Needs: brew install yt-dlp ffmpeg
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p 00_stock/youtube
yt-dlp \
  -a scripts/youtube.txt \
  -f "bv*[height<=2160]+ba/b" \
  --merge-output-format mp4 \
  -o "00_stock/youtube/%(id)s__%(title).60B.%(ext)s" \
  --no-playlist --ignore-errors --download-archive 00_stock/youtube/.done.txt
echo "Done -> 00_stock/youtube"
