#!/usr/bin/env bash
# usage: extract_frames.sh <screen_recording.mp4> <out_dir> [fps=30]
# iPhone recordings carry rotation metadata; ffmpeg auto-rotates, do NOT add transpose.
set -euo pipefail; mkdir -p "$2"
ffmpeg -y -v error -i "$1" -vf "fps=${3:-30},scale=1080:-2" -q:v 3 "$2/%04d.jpg"; ls "$2" | wc -l
