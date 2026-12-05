#!/usr/bin/env bash
# usage: build.sh <project_dir> <raw_voice.mp3> [speed=1.15] [music.mp3] [style=cards|arena]
# project_dir must contain project.json and script.txt (one sentence per line).
set -euo pipefail
D=$(cd "$1" && pwd); RAW=$2; SPEED=${3:-1.15}; MUS=${4:-}; STYLE=${5:-cards}
HERE=$(cd "$(dirname "$0")" && pwd); cd "$D"
ffmpeg -y -v error -i "$RAW" -af "atempo=$SPEED" -ar 44100 -ac 1 voice.wav
if [ -n "$MUS" ]; then ffmpeg -y -v error -i "$MUS" -ar 44100 -ac 2 music.wav; fi
python3 -I "$HERE/align.py" voice.wav script.txt align.json
if [ "$STYLE" = "arena" ]; then python3 -I "$HERE/arena.py" project.json; else python3 -I "$HERE/render.py" project.json; fi
python3 -I "$HERE/mix.py" project.json
W=$(python3 -I -c "import json;print(json.load(open('project.json')).get('workdir','render'))")
O=$(python3 -I -c "import json;print(json.load(open('project.json'))['output'])")
ffmpeg -y -v error -f concat -safe 0 -i "$W/list.txt" -c copy "$W/video_only.mp4"
ffmpeg -y -v error -i "$W/video_only.mp4" -i "$W/mix.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart "$O"
echo "done -> $O"
