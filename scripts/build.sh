#!/usr/bin/env bash
# usage: build.sh <project_dir> <raw_voice.mp3> [speed=1.1] [music.mp3]
# project_dir must contain project.json (video, shots, chips, title) and script.txt (one sentence per line).
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 <project_dir> <raw_voice.mp3> [speed=1.1] [music.mp3]" >&2; exit 2; }
[ -d "$1" ] || { echo "build.sh: khong thay thu muc du an: $1" >&2; exit 2; }
D=$(cd "$1" && pwd); RAW=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); SPEED=${3:-1.1}; MUS=${4:-}
[ -f "$RAW" ] || { echo "build.sh: khong thay file giong doc: $2" >&2; exit 2; }
[ -f "$D/project.json" ] && [ -f "$D/script.txt" ] || { echo "build.sh: thu muc du an thieu project.json hoac script.txt" >&2; exit 2; }
awk -v s="$SPEED" 'BEGIN{exit !(s>=0.5 && s<=2.0)}' || { echo "build.sh: speed phai trong khoang 0.5-2.0 (atempo)" >&2; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -z "$MUS" ] && [ -f "$HERE/../assets/nhac_nen/nhac_nen.mp3" ]; then
    MUS="$HERE/../assets/nhac_nen/nhac_nen.mp3"
fi
if [ -n "$MUS" ]; then [ -f "$MUS" ] || { echo "build.sh: khong thay file nhac: $MUS" >&2; exit 2; }; MUS=$(cd "$(dirname "$MUS")" && pwd)/$(basename "$MUS"); fi
command -v ffmpeg >/dev/null || { echo "build.sh: chua cai ffmpeg" >&2; exit 2; }
FILTERS=$(ffmpeg -hide_banner -filters 2>/dev/null || true)   # captured first: 'grep -q' on a pipe + pipefail = false SIGPIPE failure
case "$FILTERS" in *" ass "*) ;; *) echo "build.sh: ffmpeg thieu bo loc 'ass' (can ban build co libass)" >&2; exit 2;; esac
PY=${PYTHON:-python3}
# Windows (Git Bash): stdout la pipe -> Python dung cp1252 va loi UnicodeEncodeError khi in tieng Viet
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
# note: no 'python -I' here - it hides pip --user packages and made numpy/cv2 "missing" even when installed
$PY -c 'import numpy, cv2, PIL' 2>/dev/null || { echo "build.sh: thieu thu vien Python: pip install -r requirements.txt" >&2; exit 2; }
cd "$D"
T0=$(date +%s); tick(){ echo "[$(( $(date +%s) - T0 ))s] $1"; }
$PY "$HERE/kiem_tra.py" "$D" >/tmp/kiem_tra.$$ 2>&1 || { cat /tmp/kiem_tra.$$; rm -f /tmp/kiem_tra.$$; exit 2; }; rm -f /tmp/kiem_tra.$$
ffmpeg -y -v error -i "$RAW" -af "atempo=$SPEED" -ar 44100 -ac 1 voice.wav
if [ -n "$MUS" ]; then ffmpeg -y -v error -i "$MUS" -ar 44100 -ac 2 music.wav; fi
$PY "$HERE/chon_video_nen.py" project.json
$PY "$HERE/align.py" voice.wav script.txt align.json
SUBY=$($PY -c "import json;p=json.load(open('project.json',encoding='utf-8-sig'));print(p.get('sub_y', p.get('panel_cy',760)+304+266))")   # subtitles sit 266 px under the footage panel
$PY "$HERE/subs.py" align.json subs.ass "$SUBY" - project.json
$PY "$HERE/compose.py" project.json timeline
tick "can xong, uoc tinh thoi gian dung:"; $PY "$HERE/compose.py" project.json estimate | sed 's/^/        /'
$PY "$HERE/mix.py" project.json
$PY "$HERE/compose.py" project.json
tick "XONG"
