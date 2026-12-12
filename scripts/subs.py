"""Make karaoke-style ASS subtitles from align.json (one line, max 5 words, current word highlighted).
usage: python3 subs.py align.json subs.ass [y=1330] [font=/path/Anton-Regular.ttf] [project.json]
project.json (optional) theme keys: sub_font_name, sub_hi, sub_spoken, sub_upcoming, sub_outline [r,g,b], sub_outline_w, sub_box (true = dark box behind text)"""
import json, os, re, sys
from PIL import ImageFont
from fontpath import find_font
AL = json.load(open(sys.argv[1], encoding='utf-8-sig')); OUT = sys.argv[2]
Y = int(sys.argv[3]) if len(sys.argv) > 3 else 1330
TH = json.load(open(sys.argv[5], encoding='utf-8-sig')) if len(sys.argv) > 5 else {}
TH_BASE = os.path.dirname(os.path.abspath(sys.argv[5])) if len(sys.argv) > 5 else None
FONT = find_font((sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] not in ('', '-') else None) or TH.get('font'), TH_BASE)
bgr = lambda c: '&H00%02X%02X%02X&' % (c[2], c[1], c[0])
# drop punctuation, but keep "," and "." between two digits so "2,4 tỷ" / "1.5" stay numbers (was "24" / "15")
strip = lambda w: re.sub(r'(?<!\d)[,.]|[,.](?!\d)|[?!:;“”"…\\]', '', w).replace('{', '(').replace('}', ')')   # also keep ASS override chars out of the text
def ts(t):
    t = max(t, 0); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60; return f"{h}:{m:02d}:{s:05.2f}"
def size(words):
    for sz in (96, 88, 80, 72, 64):
        if ImageFont.truetype(FONT, sz).getlength(' '.join(words)) <= 990: return sz
    return 60
HI = bgr(TH['sub_hi']) if 'sub_hi' in TH else '&H005AE2FF&'              # highlight (yellow by default)
WH = bgr(TH['sub_spoken']) if 'sub_spoken' in TH else '&H00FFFFFF&'        # already spoken
GR = bgr(TH['sub_upcoming']) if 'sub_upcoming' in TH else '&H00E4DAD7&'    # upcoming
OL = bgr(TH.get('sub_outline', [0, 0, 0])); OW = TH.get('sub_outline_w', 7); FN = TH.get('sub_font_name', 'Anton')
BOX = TH.get('sub_box', False)
L = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 2", "",
     "[V4+ Styles]",
     "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
     f"Style: Sub,{FN},96,&H00FFFFFF,&H00FFFFFF,{OL},{'&H99000000' if BOX else '&H64000000'},0,0,0,0,100,100,0,0,{3 if BOX else 1},{OW},3,5,40,40,0,1", "",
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
