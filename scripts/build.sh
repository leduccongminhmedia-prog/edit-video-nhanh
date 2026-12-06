#!/usr/bin/env bash
# usage: build.sh <project_dir> <raw_voice.mp3> [speed=1.15] [music.mp3]
# project_dir must contain project.json (video, shots, chips, title) and script.txt (one sentence per line).
set -euo pipefail
D=$(cd "$1" && pwd); RAW=$2; SPEED=${3:-1.15}; MUS=${4:-}
HERE=$(cd "$(dirname "$0")" && pwd); cd "$D"
ffmpeg -y -v error -i "$RAW" -af "atempo=$SPEED" -ar 44100 -ac 1 voice.wav
if [ -n "$MUS" ]; then ffmpeg -y -v error -i "$MUS" -ar 44100 -ac 2 music.wav; fi
python3 -I "$HERE/chon_video_nen.py" project.json
python3 -I "$HERE/align.py" voice.wav script.txt align.json
python3 -I "$HERE/subs.py" align.json subs.ass
python3 -I "$HERE/compose.py" project.json timeline
python3 -I "$HERE/mix.py" project.json
python3 -I "$HERE/compose.py" project.json
