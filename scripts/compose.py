"""Vertical (1080x1920) narrated video: gameplay footage panel + illustration image cards + header + section chips.
usage:
  python3 compose.py project.json              # timeline.json + final video (needs subs + mix.wav for full build)
  python3 compose.py project.json timeline     # only write timeline.json (shot/chip times, used by mix.py)
  python3 compose.py project.json test 3 9 14  # still frames (middle of sentences 3, 9, 14) -> render/contact.jpg
  python3 compose.py project.json estimate     # render ~40 sample frames and print the estimated total build time
"""
import sys, os, json, math, re, subprocess, unicodedata, time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from fontpath import find_font
cv2.setNumThreads(2)

W, H = 1080, 1920
P = json.load(open(sys.argv[1], encoding='utf-8-sig'))
BASE = os.path.dirname(os.path.abspath(sys.argv[1]))
def path(p): return p if os.path.isabs(p) else os.path.join(BASE, p)
OUT = path(P.get('workdir', 'render')); os.makedirs(OUT, exist_ok=True)
if P.get('video', 'random') in ('random', ''): sys.exit("compose.py: 'video' dang la 'random' -> chay truoc: python3 scripts/chon_video_nen.py project.json (build.sh tu lam buoc nay)")
if not os.path.isfile(path(P.get('video', ''))): sys.exit(f"compose.py: khong thay video nen: {P.get('video')!r} (chay chon_video_nen.py hoac khai 'video': 'random')")
FPS = P.get('fps', 30)
FONT = find_font(P.get('font'), BASE)
ACC = tuple(P.get('accent', [255, 214, 60]))
WHITE = (255, 255, 255)
def rgb(key, default): return tuple(P.get(key, default))
def flag(key, default):
    """true/false from project.json; the strings "false", "0", "off", "no" also mean off (bool("false") was True)"""
    v = P.get(key, default)
    if isinstance(v, str): return v.strip().lower() not in ('false', '0', 'off', 'no', '')
    return bool(v)
# ---- theme (all optional) ----
GLITCH = flag('glitch', True) or P.get('style') == 'esport'      # glitch cuts: white flash + RGB split + noise bands + shake on every shot/chip change
D25 = flag('d3', True)                                         # 2.5D: perspective flip-in/sway cards & panel, extruded title, parallax bokeh
ESPORT = P.get('style') == 'esport'     # esports look: dark steel bg, red accent, slanted shapes, HUD brackets, glitch cuts
BG_DIM = P.get('bg_dim', 0.55); BG_TINT = P.get('bg_tint'); PANEL_STYLE = P.get('panel_style', 'bars')   # 'bars' | 'rounded'
TITLE_STROKE = rgb('title_stroke', (0, 0, 0)); TITLE_STROKE_W = P.get('title_stroke_w', 7)
CHIP_STYLE = P.get('chip_style', 'box'); CHIP_TEXT = rgb('chip_text', (18, 18, 24))                          # 'box' | 'pill'
CARD_BORDER = rgb('card_border', WHITE); BAR_H = P.get('bar_h', 10)
AL = json.load(open(path(P.get('align', 'align.json')), encoding='utf-8-sig'))
SENT = AL['sentences']; N = len(SENT)
B = [0.0] + [(SENT[k]['end'] + SENT[k + 1]['start']) / 2 for k in range(N - 1)] + [SENT[-1]['end'] + P.get('tail', 1.6)]
DUR = B[-1]
# layout
PANEL_CY = P.get('panel_cy', 760)          # centre of footage panel / image card
CARD_W, CARD_H = P.get('card_box', [1000, 760])
TITLE_Y, CHIP_Y = P.get('title_y', 170), P.get('chip_y', 300)

def font(sz): return ImageFont.truetype(FONT, sz)
def ease(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def back(x, c1=1.7):
    x = min(max(x, 0), 1); c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def norm(s): return re.sub(r'[^\wÀ-ỹ]', '', unicodedata.normalize('NFC', s.lower()))

# ---------- time specs: k | [k, "keyword"] | {"t": seconds} ----------
def tspec(spec, end=False):
    if isinstance(spec, dict): return float(spec['t'])
    if isinstance(spec, (int, float)):
        k = min(max(int(spec), 0), N - 1); return B[k + 1] if end else B[k]
    k, key = spec; k = min(max(int(k), 0), N - 1); ws = [norm(w['w']) for w in SENT[k]['words']]; kk = [norm(x) for x in key.split()]
    for i in range(len(ws) - len(kk) + 1):
        if ws[i:i + len(kk)] == kk: return max(SENT[k]['words'][i]['s'] - 0.12, B[k])
    print('WARN keyword not found', k, key); return B[k]

SHOTS = []
for idx, s in enumerate(P.get('shots', [])):
    if 'img' not in s or 'start' not in s: sys.exit(f'compose.py: shot so {idx} thieu khoa "img" hoac "start": {s}')
    a = tspec(s['start']); st = s['start']
    if 'end' in s: e = tspec(s['end'], end=True)
    elif isinstance(st, dict): e = min(a + 3.0, DUR)          # {"t": sec} without "end": show 3 s
    else: e = B[min(max(int(st[0] if isinstance(st, (list, tuple)) else st), 0), N - 1) + 1]   # st may be 3, 3.0 or [3, "kw"]
    if e <= a: print(f"WARN shot so {idx} ({s['img']}): end ({e:.2f}s) khong sau start ({a:.2f}s) -> anh se khong hien", file=sys.stderr)
    SHOTS.append(dict(s, a=a, e=e))
bad = [s['img'] for s in SHOTS if not os.path.isfile(path(s['img']))]
if bad: sys.exit('compose.py: khong thay anh trong shots: ' + ', '.join(sorted(set(bad))))   # fail now, not minutes into the render
SHOTS.sort(key=lambda x: x['a'])
for i in range(len(SHOTS) - 1): SHOTS[i]['e'] = min(SHOTS[i]['e'], SHOTS[i + 1]['a'])
CHIPS = sorted([dict(c, a=tspec(c['at'])) for c in P.get('chips', [])], key=lambda x: x['a'])

# ---------- drawing helpers ----------
def paste(c, a, x, y, alpha=1.0):
    h, w = a.shape[:2]; x, y = int(x), int(y)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0 or alpha <= 0: return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]; al = s[..., 3:4].astype(np.float32) * (alpha / 255)
    r = c[y0:y1, x0:x1].astype(np.float32)
    c[y0:y1, x0:x1] = (r + (s[..., :3].astype(np.float32) - r) * al).astype(np.uint8)
HDR_PAD = 40     # header canvas is 200 + 2*HDR_PAD tall so a 2-line title is not clipped at the top
@lru_cache(1)
def header():
    parts = P.get('title', '')
    if isinstance(parts, str): parts = [[parts, 'w']]
    toks = [(m.group(), col) for t, col in parts for m in re.finditer(r'\S+\s*|\s+', t)]
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    def clean(seg):                      # drop the spaces at both ends of a line
        seg = list(seg)
        if seg: seg[0] = (seg[0][0].lstrip(), seg[0][1]); seg[-1] = (seg[-1][0].rstrip(), seg[-1][1])
        return seg
    def width(seg, f): return sum(d0.textlength(t, font=f) for t, _ in seg)
    lines = [clean(toks)]
    for sz in (96, 88, 80, 72, 64, 56):  # one line, same sizes as before
        f = font(sz)
        if width(lines[0], f) <= W - 80: break
    else:   # still too wide at 56 px (was cut off at both sides): break into two balanced lines at a space
        cuts = [i for i in range(1, len(toks)) if toks[i - 1][0][-1:].isspace()]
        if cuts:
            for sz in (72, 64, 58, 52, 46, 40):
                f = font(sz)
                w_, i = min((max(width(clean(toks[:i]), f), width(clean(toks[i:]), f)), i) for i in cuts)
                if w_ <= W - 80 or sz == 40: lines = [clean(toks[:i]), clean(toks[i:])]; break
    ys = [100] if len(lines) == 1 else [88 - 0.52 * f.size, 88 + 0.52 * f.size]
    im = Image.new('RGBA', (W, 200 + 2 * HDR_PAD), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for seg, y in zip(lines, ys):
        y += HDR_PAD; x = (W - width(seg, f)) / 2
        if D25:    # extruded 3D block letters: stacked offset copies in a dark shade of the accent
            dark = tuple(int(v * 0.30) for v in ACC) + (255,); xx = x
            for t, col in seg:
                for i in range(11, 0, -1): d.text((xx + i * 0.7, y + i * 1.0), t, font=f, fill=dark, anchor='lm', stroke_width=TITLE_STROKE_W, stroke_fill=TITLE_STROKE)
                xx += d.textlength(t, font=f)
        for t, col in seg:
            col = ACC if col == 'a' else (WHITE if col == 'w' else tuple(col))
            d.text((x, y), t, font=f, fill=col, anchor='lm', stroke_width=TITLE_STROKE_W, stroke_fill=TITLE_STROKE); x += d.textlength(t, font=f)
    if ESPORT:
        yb = HDR_PAD + (168 if len(lines) == 1 else 88 + 1.1 * f.size + 8)
        d.polygon([(x0u := 52, yb), (x0u + 300, yb), (x0u + 282, yb + 10), (x0u - 18, yb + 10)], fill=ACC)       # red slash under the title
        d.polygon([(x0u + 312, yb), (x0u + 372, yb), (x0u + 354, yb + 10), (x0u + 294, yb + 10)], fill=(235, 238, 245))
        im = im.transform(im.size, Image.AFFINE, (1, 0.17, -17 - 0.17 * HDR_PAD, 0, 1, 0), resample=Image.BICUBIC)           # italic shear
    return np.array(im)

@lru_cache(32)
def chip_img(text):
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    for sz in (54, 50, 46, 42, 38, 34):     # shrink a long chip so it stays inside the frame (was 54 px always -> ran off the edges)
        f = font(sz); tw = d.textlength(text, font=f)
        if tw + 70 <= W - 70: break
    bw, bh, pd = int(tw + 70), 92, 30; RAD = 46 if CHIP_STYLE == 'pill' else 20
    g = Image.new('RGBA', (bw + 2 * pd, bh + 2 * pd), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((pd, pd, pd + bw, pd + bh), radius=RAD, fill=ACC + (160,)); g = g.filter(ImageFilter.GaussianBlur(14))
    im = Image.new('RGBA', g.size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if ESPORT:
        sk = 26; poly = [(pd + sk, pd), (pd + bw, pd), (pd + bw - sk, pd + bh), (pd, pd + bh)]
        g = Image.new('RGBA', g.size, (0, 0, 0, 0)); ImageDraw.Draw(g).polygon(poly, fill=ACC + (150,)); g = g.filter(ImageFilter.GaussianBlur(14))
        d.polygon(poly, fill=ACC + (255,)); d.line([(pd + sk + 8, pd + bh - 8), (pd + sk + 60, pd + bh - 8)], fill=(255, 255, 255, 230), width=4)
    else: d.rounded_rectangle((pd, pd, pd + bw, pd + bh), radius=RAD, fill=ACC + (255,))
    d.text((pd + bw / 2, pd + bh / 2 + 2), text, font=f, fill=CHIP_TEXT, anchor='mm')
    return np.array(Image.alpha_composite(g, im))

@lru_cache(64)
def card(img, crop=None):
    im = Image.open(path(img)).convert('RGB')
    if crop:                                     # [x0, y0, x1, y1] e.g. to cut a corner logo
        x0, y0, x1, y1 = [int(v) for v in crop]
        cx = (max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1))   # PIL pads out-of-range crops with black
        if cx != (x0, y0, x1, y1): print(f'WARN crop {list(crop)} vuot kich thuoc anh {img} ({im.width}x{im.height}) -> cat lai thanh {list(cx)}', file=sys.stderr)
        if cx[2] > cx[0] and cx[3] > cx[1]: im = im.crop(cx)
    bw = 8; mw, mh = CARD_W - 2 * bw, CARD_H - 2 * bw
    s = min(mw / im.width, mh / im.height, 2.2)  # never upscale more than 2.2x
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    cw, ch = im.width + 2 * bw, im.height + 2 * bw; pd = 40
    out = Image.new('RGBA', (cw + 2 * pd, ch + 2 * pd), (0, 0, 0, 0))
    sh = Image.new('L', out.size, 0); ImageDraw.Draw(sh).rounded_rectangle((pd + 6, pd + 22, pd + cw + 6, pd + ch + 22), radius=(8 if ESPORT else 30), fill=170)
    out.putalpha(sh.filter(ImageFilter.GaussianBlur(18)))
    m = Image.new('L', (cw, ch), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=(4 if ESPORT else 28), fill=255)
    fr = Image.new('RGBA', (cw, ch), CARD_BORDER + (255,))
    mi = Image.new('L', im.size, 0); ImageDraw.Draw(mi).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=(2 if ESPORT else 22), fill=255)
    fr.paste(im, (bw, bw), mi); out.paste(fr, (pd, pd), m)
    return np.array(out)

# ---------- footage ----------
PW, PH = W, int(round(W * 9 / 16 / 2)) * 2      # 1080x608 panel
# "fit": "cover" (default: fill the panel, crop the overflow - no black bars) | "contain" (keep the whole picture, bars if the clip is not 16:9)
FIT = (f"scale={PW}:{PH}:force_original_aspect_ratio=increase,crop={PW}:{PH}" if P.get('fit', 'cover') == 'cover'
       else f"scale={PW}:{PH}:force_original_aspect_ratio=decrease,pad={PW}:{PH}:(ow-iw)/2:(oh-ih)/2")
class Footage:
    """Sequential footage frames. Each time the clip runs out it restarts with the next variant
    (zoomed-in crop, different start point) so a repeat does not look like a copy."""
    VARIANTS = [dict(zoom=1.0, start=0.0), dict(zoom=1.18, start=0.5), dict(zoom=1.1, start=0.25), dict(zoom=1.25, start=0.75)]
    def __init__(self):
        self.p = 0; self.proc = None; self.fb = PW * PH * 3; self.last = np.zeros((PH, PW, 3), np.uint8); self.dead = False; self.open()
    def open(self):
        v = (P.get('loop_variants') or self.VARIANTS)[self.p % len(P.get('loop_variants') or self.VARIANTS)]
        ss = P.get('video_offset', 0) if self.p == 0 else v.get('start', 0) * video_dur()
        z = v.get('zoom', 1.0)
        vf = f"fps={FPS}," + auto_crop() + (f"crop=iw/{z}:ih/{z}," if z > 1 else '') + \
             FIT
        cmd = ['ffmpeg', '-v', 'error', '-ss', str(ss), '-i', path(P['video']), '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        if self.proc: self.proc.kill()
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=self.fb * 4)
    def next(self):
        if self.dead: return self.last
        buf = self.proc.stdout.read(self.fb)
        tries = 0
        while len(buf) < self.fb:
            # a variant can yield no frame (start past the end, ffmpeg error): try the next ones, but never
            # reopen ffmpeg on every following frame - after a full round of failures keep the last frame
            tries += 1
            if tries > len(P.get('loop_variants') or self.VARIANTS) + 1:
                print('WARN footage: khong doc duoc them khung hinh nao -> giu khung cuoi', file=sys.stderr, flush=True)
                self.dead = True; return self.last
            self.p += 1; self.open(); buf = self.proc.stdout.read(self.fb)
            if self.p == 1: print('footage ran out -> repeating with variant', flush=True)
        if len(buf) == self.fb: self.last = np.frombuffer(buf, np.uint8).reshape(PH, PW, 3)
        return self.last
    def close(self):
        if self.proc: self.proc.kill()
@lru_cache(1)
def auto_crop():
    """strip black borders baked into the clip (e.g. phone screen recordings): ffmpeg cropdetect at 3 points, take the intersection. 'crop_video': 'off' | 'x:y:w:h' overrides."""
    ov = P.get('crop_video', 'auto')
    if ov == 'off': return ''
    if ov != 'auto': x, y, w, h = [int(v) for v in ov.split(':')]; return f'crop={w}:{h}:{x}:{y},'
    d = video_dur(); boxes = []
    for f in (0.2, 0.5, 0.8):
        r = subprocess.run(['ffmpeg', '-hide_banner', '-ss', str(d * f if d < 1e8 else 5), '-t', '2', '-i', path(P['video']), '-vf', 'cropdetect=limit=24:round=2:reset=0', '-f', 'null', '-'], capture_output=True, text=True)
        m = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', r.stderr)
        if m: boxes.append(tuple(int(v) for v in m[-1]))
    if not boxes: return ''
    x0 = max(b[2] for b in boxes); y0 = max(b[3] for b in boxes); x1 = min(b[2] + b[0] for b in boxes); y1 = min(b[3] + b[1] for b in boxes)
    pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path(P['video'])], capture_output=True, text=True).stdout.strip().split(',')
    try: vw, vh = int(pr[0]), int(pr[1])
    except Exception: return ''
    w, h = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
    if w < vw * 0.5 or h < vh * 0.5 or (vw - w < vw * 0.02 and vh - h < vh * 0.02): return ''     # nothing to strip (or a suspicious result)
    print(f'auto crop: removing black borders -> crop={w}:{h}:{x0}:{y0}'); return f'crop={w}:{h}:{x0}:{y0},'
@lru_cache(1)
def video_dur():
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path(P['video'])], capture_output=True, text=True)
    return float(r.stdout.strip() or 1e9)
def footage_at(t):
    d = video_dur()
    for ss in (t % d, max(t % d - 0.5, 0), 0):      # the last ~30 ms of a clip can return no frame -> step back
        cmd = ['ffmpeg', '-v', 'error', '-ss', str(ss), '-i', path(P['video']), '-frames:v', '1',
               '-vf', auto_crop() + FIT, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        out = subprocess.run(cmd, capture_output=True).stdout
        if len(out) == PW * PH * 3: return np.frombuffer(out, np.uint8).reshape(PH, PW, 3)
    return np.zeros((PH, PW, 3), np.uint8)

@lru_cache(1)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = ((xx - W / 2) / (W / 2)) ** 2 * 0.5 + ((yy - H / 2) / (H / 2)) ** 2 * 0.9
    return np.repeat((np.clip(r - 0.2, 0, 1) ** 1.3 * 110).astype(np.uint8)[..., None], 3, 2)

@lru_cache(1)
def rounded_panel():
    """rounded footage window: width, height, (glow_rgba, border_rgba), corner mask"""
    pw_, ph_, r, bw = 1000, 563, 38, 6; pd = 40
    glow = Image.new('RGBA', (pw_ + 2 * pd, ph_ + 2 * pd), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((pd - 4, pd - 4, pd + pw_ + 4, pd + ph_ + 4), radius=r + 4, fill=ACC + (150,)); glow = glow.filter(ImageFilter.GaussianBlur(16))
    fr = Image.new('RGBA', (pw_, ph_), (0, 0, 0, 0)); d = ImageDraw.Draw(fr)
    d.rounded_rectangle((0, 0, pw_ - 1, ph_ - 1), radius=r, outline=ACC + (255,), width=bw)
    mk = Image.new('L', (pw_, ph_), 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, pw_ - 1, ph_ - 1), radius=r, fill=255)
    return pw_, ph_, (np.array(glow), np.array(fr)), (np.array(mk, np.float32) / 255)[..., None]

# ---------- 2.5D ----------
def tilt(a, ry, rx, sc=1.0, f=2600.0):
    """perspective-rotate an RGBA array around Y (ry deg) and X (rx deg); premultiplied warp so edges stay clean"""
    h, w = a.shape[:2]; ow, oh = int(w * 1.38 * sc) + 4, int(h * 1.30 * sc) + 4
    ay, ax = math.radians(ry), math.radians(rx); dst = []
    for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        x1 = x * math.cos(ay); z1 = -x * math.sin(ay); y1 = y * math.cos(ax) - z1 * math.sin(ax); z2 = y * math.sin(ax) + z1 * math.cos(ax)
        k = f / (f + z2) * sc; dst.append((ow / 2 + x1 * k, oh / 2 + y1 * k))
    M = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), np.float32(dst))
    al = a[..., 3:4].astype(np.float32) / 255; pm = np.dstack([(a[..., :3] * al).astype(np.uint8), a[..., 3]])
    o = cv2.warpPerspective(pm, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    A = o[..., 3:4].astype(np.float32); rgb = np.where(A > 0, o[..., :3].astype(np.float32) * 255 / np.maximum(A, 1), 0)
    return np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), o[..., 3]])
def sway(t, k=1.0): return 4.2 * k * math.sin(t * 1.25), 2.4 * k * math.sin(t * 0.85 + 1.0)
@lru_cache(1)
def parts_sprites():
    rs = np.random.RandomState(14); out = []
    for i in range(16):
        r = int(rs.choice([5, 8, 12, 18, 26])); s = np.zeros((r * 4, r * 4, 4), np.uint8); cv2.circle(s, (r * 2, r * 2), r, ACC + (255,), -1)
        s = cv2.GaussianBlur(s, (0, 0), max(r * 0.45, 1.5)); s[..., 3] = (s[..., 3] * (0.14 + 0.05 * (r / 26))).astype(np.uint8)
        out.append((s, rs.randint(0, W), rs.randint(0, H), 18 + r * 2.2, rs.uniform(0, 6.28)))
    return out
def bokeh(c, t):
    for s, x, y0, sp, ph in parts_sprites():
        paste(c, s, x + 26 * math.sin(t * 0.5 + ph) - s.shape[1] // 2, (y0 - t * sp) % (H + 120) - 60 - s.shape[0] // 2)
def panel_rgba(fr):
    pw_, ph_, ov, mk = rounded_panel(); new = cv2.resize(fr, (pw_, ph_), interpolation=cv2.INTER_AREA)
    a = np.dstack([new, (mk[..., 0] * 255).astype(np.uint8)]); b = ov[1].astype(np.float32); ba = b[..., 3:4] / 255
    a[..., :3] = (a[..., :3] * (1 - ba) + b[..., :3] * ba).astype(np.uint8); a[..., 3] = np.maximum(a[..., 3], b[..., 3]); return a, ov[0]

# ---------- esports look ----------
STEEL = (150, 165, 190)
@lru_cache(1)
def es_static():
    hatch = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(hatch)
    for x in range(-H, W, 46): d.line([(x, H), (x + int(H * 0.55), 0)], fill=(255, 255, 255, 9), width=2)     # diagonal hatch
    for y in range(0, H, 4): d.line([(0, y), (W, y)], fill=(0, 0, 0, 30), width=1)                          # scanlines
    ys = np.linspace(0, 1, H, dtype=np.float32)[:, None]; a = (np.clip((ys - 0.60) / 0.40, 0, 1) ** 2 * 130)
    g = np.zeros((H, W, 4), np.uint8); g[..., 0], g[..., 1], g[..., 2] = ACC; g[..., 3] = np.broadcast_to(a, (H, W)).astype(np.uint8)   # red floor glow
    return np.array(Image.alpha_composite(Image.fromarray(g, 'RGBA'), hatch))
@lru_cache(1)
def es_streak():
    x = np.linspace(0, np.pi, 260, dtype=np.float32); a = (np.sin(x) ** 2 * 30).astype(np.uint8)
    s = np.zeros((H, 260, 4), np.uint8); s[..., :3] = 255; s[..., 3] = a[None, :]; return s
@lru_cache(16)
def es_hud(w, h):
    """red corner brackets around a w x h box (RGBA, 30 px margin)"""
    m = 30; im = Image.new('RGBA', (w + 2 * m, h + 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(im); L, T = 70, 7; o = 12
    for (x, y, sx, sy) in ((m - o, m - o, 1, 1), (m + w + o, m - o, -1, 1), (m - o, m + h + o, 1, -1), (m + w + o, m + h + o, -1, -1)):
        d.polygon([(x, y), (x + sx * L, y), (x + sx * L, y + sy * T), (x + sx * T, y + sy * T), (x + sx * T, y + sy * L), (x, y + sy * L)], fill=ACC + (255,))
    return np.array(im)
@lru_cache(1)
def es_panel_masks():
    pw_, ph_, cut = 1000, 563, 34
    poly = [(cut, 0), (pw_, 0), (pw_, ph_ - cut), (pw_ - cut, ph_), (0, ph_), (0, cut)]
    mk = Image.new('L', (pw_, ph_), 0); ImageDraw.Draw(mk).polygon(poly, fill=255)
    bd = Image.new('RGBA', (pw_, ph_), (0, 0, 0, 0)); ImageDraw.Draw(bd).line(poly + [poly[0]], fill=(235, 240, 250, 255), width=3)
    return pw_, ph_, (np.array(mk, np.float32) / 255)[..., None], np.array(bd)
@lru_cache(64)
def es_text(txt, sz, col, bg=None):
    f = font(sz); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); tw = int(d.textlength(txt, font=f)) + (28 if bg else 0); hh = int(sz * 1.35)
    im = Image.new('RGBA', (tw, hh), (bg + (255,)) if bg else (0, 0, 0, 0)); ImageDraw.Draw(im).text((tw / 2, hh / 2), txt, font=f, fill=col, anchor='mm')
    return np.array(im)
def es_panel(c, fr, t):
    pw_, ph_, mk, bd = es_panel_masks(); x0_, y0_ = W // 2 - pw_ // 2, PANEL_CY - ph_ // 2
    reg = c[y0_:y0_ + ph_, x0_:x0_ + pw_].astype(np.float32); new = cv2.resize(fr, (pw_, ph_), interpolation=cv2.INTER_AREA).astype(np.float32)
    c[y0_:y0_ + ph_, x0_:x0_ + pw_] = (reg + (new - reg) * mk).astype(np.uint8)
    paste(c, bd, x0_, y0_); h = es_hud(pw_, ph_); paste(c, h, W // 2 - h.shape[1] // 2, PANEL_CY - h.shape[0] // 2)
    if int(t * 2) % 2 == 0: paste(c, es_text('● LIVE', 30, (255, 255, 255), ACC), x0_ + 22, y0_ + 22)
    paste(c, es_text('%02d:%02d' % (int(t) // 60, int(t) % 60), 28, (235, 240, 250)), x0_ + pw_ - 110, y0_ + ph_ - 56)
def es_fx(c, t, lt):
    """cut transitions: white flash, RGB split, glitch bands, small shake - strongest right after a shot/chip change"""
    if lt < 0.10: c = cv2.add(c, (int(110 * (1 - lt / 0.10)),) * 3 + (0,))
    if lt < 0.28:
        k = 1 - lt / 0.28; dx = int(24 * k); rs = np.random.RandomState(int(t * 30) + 7)
        c = np.ascontiguousarray(c); c[..., 0] = np.roll(c[..., 0], dx, 1); c[..., 2] = np.roll(c[..., 2], -dx, 1)
        for _ in range(3):
            y0 = rs.randint(250, 1500); hh = rs.randint(30, 110); c[y0:y0 + hh] = np.roll(c[y0:y0 + hh], int(rs.choice([-1, 1]) * 46 * k), 1)
        if lt < 0.18:
            M = np.float32([[1, 0, rs.randint(-9, 10) * k], [0, 1, rs.randint(-9, 10) * k]]); c = cv2.warpAffine(c, M, (W, H), borderMode=cv2.BORDER_REPLICATE)
    return c
def es_progress(c, t):
    x0, x1, y = 60, W - 60, H - 64; cv2.rectangle(c, (x0, y), (x1, y + 10), (46, 52, 66), -1)
    cv2.rectangle(c, (x0, y), (x0 + int((x1 - x0) * min(t / DUR, 1)), y + 10), ACC, -1)
    for ch in CHIPS:
        if ch.get('text'): xx = x0 + int((x1 - x0) * ch['a'] / DUR); cv2.rectangle(c, (xx - 2, y - 8), (xx + 2, y + 18), (235, 240, 250), -1)
    paste(c, es_text('%02d:%02d / %02d:%02d' % (int(t) // 60, int(t) % 60, int(DUR) // 60, int(DUR) % 60), 30, STEEL), x0 - 8, y - 56)
def ev_age(t):
    """seconds since the last shot start / shot end / chip change"""
    ev = [-9.0] + [s['a'] for s in SHOTS if s['a'] <= t] + [s['e'] for s in SHOTS if s['e'] <= t] + [x['a'] for x in CHIPS if x['a'] <= t and x.get('text')]
    return t - max(ev)
def compose(t, fr):
    # blurred, darkened background from the footage itself
    cw = int(PH * 9 / 16); x0 = (PW - cw) // 2
    bg = cv2.resize(fr[:, x0:x0 + cw], (90, 160), interpolation=cv2.INTER_AREA)
    bg = cv2.GaussianBlur(bg, (0, 0), 6)
    if D25:
        sx = int(30 * math.sin(t * 0.8))
        c = cv2.resize(bg, (W + 80, H), interpolation=cv2.INTER_LINEAR)[:, 40 + sx:40 + sx + W].copy()
    else:
        c = cv2.resize(bg, (W, H), interpolation=cv2.INTER_LINEAR)
    c = cv2.convertScaleAbs(c, alpha=BG_DIM)
    if BG_TINT: c = cv2.addWeighted(c, 0.72, np.full_like(c, BG_TINT), 0.28, 0)
    cv2.subtract(c, vignette(), dst=c)
    if D25: bokeh(c, t)
    if ESPORT:
        paste(c, es_static(), 0, 0); paste(c, es_streak(), int((t * 240) % (W + 700)) - 340, 0)
    shot = next((s for s in SHOTS if s['a'] <= t < s['e']), None)
    py = PANEL_CY - PH // 2
    if shot is None and D25:
        a, glow = panel_rgba(fr)
        ry, rx = sway(t); ph0 = max(ev_age(t), 0)
        paste(c, glow, W // 2 - glow.shape[1] // 2, PANEL_CY - glow.shape[0] // 2, 0.8)
        ft_ = tilt(a, ry + 64 * (1 - ease(ph0 / 0.55)) ** 1, rx, 1.0); paste(c, ft_, W // 2 - ft_.shape[1] // 2, PANEL_CY - ft_.shape[0] // 2, min(ph0 / 0.12, 1))
    elif shot is None and ESPORT: es_panel(c, fr, t)
    elif shot is None and PANEL_STYLE == 'rounded':
        pw_, ph_, ov, mk = rounded_panel(); x0_, y0_ = W // 2 - pw_ // 2, PANEL_CY - ph_ // 2
        paste(c, ov[0], W // 2 - ov[0].shape[1] // 2, PANEL_CY - ov[0].shape[0] // 2)          # glow behind
        reg = c[y0_:y0_ + ph_, x0_:x0_ + pw_].astype(np.float32); new = cv2.resize(fr, (pw_, ph_), interpolation=cv2.INTER_AREA).astype(np.float32)
        c[y0_:y0_ + ph_, x0_:x0_ + pw_] = (reg + (new - reg) * mk).astype(np.uint8)            # clip to rounded corners
        paste(c, ov[1], W // 2 - ov[1].shape[1] // 2, PANEL_CY - ov[1].shape[0] // 2)          # border
    elif shot is None:
        c[py:py + PH] = fr; cv2.rectangle(c, (0, py - 3), (W, py - 1), ACC, -1); cv2.rectangle(c, (0, py + PH), (W, py + PH + 2), ACC, -1)
    else:
        lt, L = t - shot['a'], shot['e'] - shot['a']
        cd = card(shot['img'], tuple(shot['crop']) if shot.get('crop') else None)
        # pop-in only; after 0.38 s the card stays perfectly still (no slow zoom -> no 1px jitter)
        s = 0.82 + 0.18 * back(lt / 0.38) if lt < 0.38 else 1.0
        al = min(1.0, lt / 0.15) * min(1.0, max(L - lt, 0) / 0.15)
        if D25:     # flip in around the Y axis, gentle sway, quick turn-away at the end
            ry, rx = sway(t, min(lt / 0.6, 1)); out_ = max(0.0, 0.22 - (L - lt)) / 0.22
            im = tilt(cd, ry + 68 * (1 - ease(lt / 0.5)) - 55 * out_ ** 2, rx, 0.86 + 0.14 * back(lt / 0.5, 1.2) if lt < 0.5 else 1.0)
        else: im = cv2.resize(cd, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR) if abs(s - 1) > 0.004 else cd
        paste(c, im, W // 2 - im.shape[1] // 2, PANEL_CY - im.shape[0] // 2, al)
        if ESPORT and lt > 0.2: hd = es_hud(cd.shape[1] - 80, cd.shape[0] - 80); paste(c, hd, W // 2 - hd.shape[1] // 2, PANEL_CY - hd.shape[0] // 2, min((lt - 0.2) / 0.15, 1))
    if ESPORT and t < 0.6: paste(c, header(), 0, TITLE_Y - 100 - HDR_PAD - int(40 * (1 - ease(t / 0.45))), ease(t / 0.35))
    else: paste(c, header(), 0, TITLE_Y - 100 - HDR_PAD)
    ch = next((x for x in reversed(CHIPS) if x['a'] <= t), None)
    if ch and ch.get('text'):
        im = chip_img(ch['text']); s = max(back((t - ch['a']) / 0.35), 0.01)
        if ESPORT:      # slide in from the left with overshoot
            u = (t - ch['a']) / 0.4; paste(c, im, W // 2 - im.shape[1] // 2 - int((1 - back(u, 1.2)) * 560 if u < 1 else 0), CHIP_Y - im.shape[0] // 2, min(max(u * 2.5, 0), 1))
            im2 = None
        else: im2 = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR) if s < 0.995 else im
        if im2 is not None: paste(c, im2, W // 2 - im2.shape[1] // 2, CHIP_Y - im2.shape[0] // 2)
    if ESPORT: es_progress(c, t)
    else: c[H - BAR_H - 4:H - 4, :int(W * min(t / DUR, 1))] = ACC
    if GLITCH: c = es_fx(c, t, ev_age(t))
    if t < 0.2: c = (c * (t / 0.2)).astype(np.uint8)
    if DUR - t < 0.6: c = (c * max((DUR - t) / 0.6, 0)).astype(np.uint8)
    return c

def write_timeline():
    ev = [[s['a'], 'shot'] for s in SHOTS] + [[c['a'], 'chip'] for c in CHIPS if c.get('text')]
    json.dump({'B': B, 'DUR': DUR, 'events': sorted(ev)}, open(f'{OUT}/timeline.json', 'w'))

if __name__ == '__main__':
    write_timeline()
    if len(sys.argv) > 2 and sys.argv[2] == 'timeline': sys.exit()
    if len(sys.argv) > 2 and sys.argv[2] == 'test':
        ks = [min(max(int(x), 0), N - 1) for x in sys.argv[3:]] or list(range(N)); ims = []
        pause_ = P.get('pause_footage_on_shots', True)
        def footage_time(t):
            """same rule as the real render: footage only advances on frames where no image card covers it"""
            n_ = int(t * FPS); adv = sum(1 for i in range(1, n_ + 1)
                                         if not (pause_ and any(s_['a'] + 0.4 <= i / FPS < s_['e'] - 0.15 for s_ in SHOTS)))
            return P.get('video_offset', 0) + adv / FPS
        for k in ks:
            t = (SENT[k]['start'] + SENT[k]['end']) / 2
            ims.append(Image.fromarray(compose(t, footage_at(footage_time(t)))).resize((360, 640)))
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols; S = Image.new('RGB', (360 * cols, 640 * rows))
        for i, im in enumerate(ims): S.paste(im, ((i % cols) * 360, (i // cols) * 640))
        S.save(f'{OUT}/contact.jpg', quality=85); print('contact', f'{OUT}/contact.jpg'); sys.exit()
    ft = Footage(); n = int(round(DUR * FPS))
    pause = P.get('pause_footage_on_shots', True)   # footage only advances while it is on screen
    THREADS = int(P.get('threads', min(4, os.cpu_count() or 2)))
    def frames(i0, i1, fr):
        """sequential footage read (cheap) -> list of (t, frame); compose() itself is run in parallel"""
        out = []
        for i in range(i0, i1):
            t = i / FPS; covered = any(s_['a'] + 0.4 <= t < s_['e'] - 0.15 for s_ in SHOTS)
            if not (pause and covered) and i: fr = ft.next()
            out.append((t, fr))
        return out, fr
    def fmt(s): s = int(round(s)); return f'{s // 60} phut {s % 60:02d} giay' if s >= 60 else f'{s} giay'
    ENC_OVERHEAD = 1.25      # libx264 + subtitles run beside compose(); measured ~25% on top of compose time
    if len(sys.argv) > 2 and sys.argv[2] == 'estimate':
        k = min(40, n); ft.next(); t0 = time.time()
        with ThreadPoolExecutor(THREADS) as ex:
            fr = ft.next(); fl, fr = frames(0, k, fr); list(ex.map(lambda a: compose(*a), fl))
        spf = (time.time() - t0) / k; est = spf * n * ENC_OVERHEAD + 3
        print(f'ESTIMATE {fmt(est)} ({n} khung hinh, {spf * 1000:.0f} ms/khung, {THREADS} luong)'); ft.close(); sys.exit()
    subs = path(P.get('subs', 'subs.ass')); fontsdir = os.path.dirname(FONT)
    esc = lambda p: p.replace('\\', '/').replace("'", "'\\\\\\''").replace(':', '\\:')   # ffmpeg filter-arg escaping
    vf = f"ass=filename='{esc(subs)}':fontsdir='{esc(fontsdir)}'" if os.path.exists(subs) else 'null'
    mix = path(P.get('mix', f'{OUT}/mix.wav'))
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
    if os.path.exists(mix): cmd += ['-i', mix]
    cmd += ['-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p']
    if os.path.exists(mix): cmd += ['-c:a', 'aac', '-b:a', '192k', '-shortest']
    cmd += ['-movflags', '+faststart', path(P.get('output', 'output.mp4'))]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE); fr = ft.next(); T0 = time.time(); CH = max(THREADS * 4, 8)
    with ThreadPoolExecutor(THREADS) as ex:
        for i0 in range(0, n, CH):
            fl, fr = frames(i0, min(i0 + CH, n), fr)
            for img in ex.map(lambda a: compose(*a), fl):
                try: enc.stdin.write(np.ascontiguousarray(img).tobytes())
                except BrokenPipeError: sys.exit('compose.py: ffmpeg dung giua chung (kiem tra duong dan phu de/font/am thanh o dong loi phia tren)')
            done = min(i0 + CH, n); el = time.time() - T0
            if i0 and (i0 // CH) % max(1, (FPS * 10) // CH) == 0 or done == n:
                print(f'{done / FPS:.0f}s / {DUR:.0f}s  (da {fmt(el)}, con ~{fmt(el / done * (n - done))})', flush=True)
    enc.stdin.close(); enc.wait(); ft.close(); print('done ->', P.get('output', 'output.mp4'), f'(dung hinh mat {fmt(time.time() - T0)})')
