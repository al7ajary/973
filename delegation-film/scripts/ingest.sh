#!/usr/bin/env bash
# Prepares every clip for the edit:
#  1) probes each file into 04_work/inventory.csv
#  2) makes a 9:16 1080x1920 25fps mezzanine (H.264 high quality) in 04_work/mezz/
#  3) makes a contact sheet (6 frames) per clip in 04_work/sheets/ for fast review
# Usage: bash scripts/ingest.sh
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p 04_work/mezz 04_work/sheets
inv=04_work/inventory.csv
echo "file,width,height,fps,duration_s,codec" > "$inv"
find 00_stock 01_shoot -type f \( -iname '*.mp4' -o -iname '*.mov' -o -iname '*.mxf' -o -iname '*.mkv' -o -iname '*.webm' -o -iname '*.m4v' \) | sort | while read -r f; do
  base=$(echo "$f" | sed 's#/#__#g; s#\.[^.]*$##')
  meta=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate,codec_name -show_entries format=duration -of csv=p=0:s=, "$f" | tr '\n' ',' )
  echo "\"$f\",$meta" >> "$inv"
  out="04_work/mezz/$base.mp4"
  [ -f "$out" ] || ffmpeg -nostdin -v error -y -i "$f" \
    -vf "scale=-2:1920:flags=lanczos,crop=1080:1920,fps=25,format=yuv420p" \
    -c:v libx264 -preset slow -crf 14 -an "$out"
  sheet="04_work/sheets/$base.jpg"
  [ -f "$sheet" ] || ffmpeg -nostdin -v error -y -i "$f" \
    -vf "fps=6/$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f" | cut -d. -f1 | awk '{print ($1<1)?1:$1}'),scale=480:-2,tile=6x1" \
    -frames:v 1 "$sheet"
  echo "ok  $f"
done
echo "Inventory: $inv"
