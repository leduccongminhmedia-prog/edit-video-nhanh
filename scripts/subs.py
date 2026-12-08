"""Make karaoke-style ASS subtitles from align.json (one line, max 5 words, current word highlighted).
usage: python3 subs.py align.json subs.ass [y=1330] [font=/path/Anton-Regular.ttf]"""
import json, re, sys
from PIL import ImageFont
from fontpath import find_font
AL = json.load(open(sys.argv[1], encoding='utf-8')); OUT = sys.argv[2]
Y = int(sys.argv[3]) if len(sys.argv) > 3 else 1330
FONT = find_font(sys.argv[4] if len(sys.argv) > 4 else None)
strip = lambda w: re.sub(r'[,.?!:;“”"…\\]', '', w).replace('{', '(').replace('}', ')')   # also keep ASS override chars out of the text
def ts(t):
    t = max(t, 0); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60; return f"{h}:{m:02d}:{s:05.2f}"
def size(words):
    for sz in (96, 88, 80, 72, 64):
        if ImageFont.truetype(FONT, sz).getlength(' '.join(words)) <= 990: return sz
    return 60
HI, WH, GR = '&H005AE2FF&', '&H00FFFFFF&', '&H00E4DAD7&'   # highlight (yellow), spoken (white), upcoming (grey)
L = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 2", "",
     "[V4+ Styles]",
     "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
     "Style: Sub,Anton,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,7,3,5,40,40,0,1", "",
     "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
S = AL['sentences']; EV = []
for k, s in enumerate(S):
    ws = s['words']; nxt = S[k + 1]['start'] if k + 1 < len(S) else s['end'] + 1.2
    for gi, (g0, g1) in enumerate(s['groups']):
        words = [strip(ws[i]['w']) for i in range(g0, g1 + 1)]; sz = size(words)
        gend = ws[s['groups'][gi + 1][0]]['s'] if gi + 1 < len(s['groups']) else min(s['end'] + 0.35, nxt)
        for j, i in enumerate(range(g0, g1 + 1)):
            a = ws[i]['s'] if j else ws[g0]['s'] - 0.05
            b = ws[i + 1]['s'] if i < g1 else gend
            parts = [f"{{\\c{HI if jj == j else (WH if jj < j else GR)}}}{w}" for jj, w in enumerate(words)]
            pop = '{\\fscx108\\fscy108\\t(0,120,\\fscx100\\fscy100)}' if j == 0 else ''
            EV.append([a, b, f"{{\\pos(540,{Y})\\fs{sz}}}{pop}" + ' '.join(parts)])
# never show two lines at once: each event ends no later than the next one starts
EV.sort(key=lambda e: e[0])
for i in range(len(EV) - 1): EV[i][1] = min(EV[i][1], EV[i + 1][0])
for a, b, txt in EV:
    if b - a > 0.005: L.append(f"Dialogue: 0,{ts(a)},{ts(b)},Sub,,0,0,0,,{txt}")
open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n'); print('subs', len(L))
