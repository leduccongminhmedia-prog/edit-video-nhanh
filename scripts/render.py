"""Vertical (1080x1920) A-vs-B comparison video renderer.

usage:
  python3 render.py project.json            # full render -> project['output']
  python3 render.py project.json test 3 12  # test frames for scene 3 at 50%, scene 12 ...

project.json keys (see SKILL.md for full schema):
  align: path to align.json (from align.py), voice: speech wav (already sped up),
  music: background music file, sides: {a:{name,color}, b:{name,color}}, title parts,
  scenes: one per sentence: {layout, a, b, img, overlays:[...] }
"""
import sys, os, json, math, re, subprocess, glob, unicodedata
from functools import lru_cache
from multiprocessing import Pool
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
cv2.setNumThreads(1)

W, H, FPS = 1080, 1920, 30
P = json.load(open(sys.argv[1], encoding='utf-8'))
BASE = os.path.dirname(os.path.abspath(sys.argv[1]))
def path(p): return p if os.path.isabs(p) else os.path.join(BASE, p)
OUT = path(P.get('workdir', 'render')); os.makedirs(OUT, exist_ok=True)
AL = json.load(open(path(P['align']), encoding='utf-8'))
FONT = P.get('font', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
COL = {k: tuple(v['color']) for k, v in P['sides'].items()}
COL['both'] = tuple(P.get('accent', [255, 226, 90]))
WHITE = (255, 255, 255)
TAIL = P.get('tail', 1.6)
SENT = AL['sentences']
N = len(SENT)
# scene boundaries: pause midpoints between sentences
B = [0.0] + [(SENT[k]['end'] + SENT[k + 1]['start']) / 2 for k in range(N - 1)] + [SENT[-1]['end'] + TAIL]
DUR = B[-1]
SC = P['scenes']
assert len(SC) == N, f"{len(SC)} scenes for {N} sentences"

def font(sz): return ImageFont.truetype(FONT, sz)
def ease(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def back(x, c1=1.9):
    x = min(max(x, 0), 1); c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def norm(s): return re.sub(r'[^\wÀ-ỹ]', '', unicodedata.normalize('NFC', s.lower()))

# ---------- time helpers ----------
def word_time(k, key):
    """local time (s from scene start) of keyword phrase in sentence k; number -> seconds."""
    if isinstance(key, (int, float)): return float(key)
    ws = [norm(w['w']) for w in SENT[k]['words']]; kk = [norm(x) for x in key.split()]
    for i in range(len(ws) - len(kk) + 1):
        if ws[i:i + len(kk)] == kk: return SENT[k]['words'][i]['s'] - B[k]
    print('WARN keyword not found', k, key); return 0.3

# ---------- drawing helpers ----------
def paste(c, a, x, y, alpha=1.0):
    h, w = a.shape[:2]; x, y = int(x), int(y)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]; al = s[..., 3:4].astype(np.float32) * (alpha / 255)
    r = c[y0:y1, x0:x1].astype(np.float32)
    c[y0:y1, x0:x1] = (r + (s[..., :3].astype(np.float32) - r) * al).astype(np.uint8)
def scaled(a, s):
    if abs(s - 1) < 0.01: return a
    return cv2.resize(a, (max(int(a.shape[1] * s), 1), max(int(a.shape[0] * s), 1)), interpolation=cv2.INTER_LINEAR)
def text_rgba(text, size, fill, stroke=8, stroke_fill=(0, 0, 0), glow=None, pad=40):
    f = font(size); d = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    w, h = r - l + 2 * pad, b - t + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad - l, pad - t), text, font=f, fill=glow + (200,), stroke_width=stroke + 6, stroke_fill=glow + (200,))
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(18)))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return np.array(im)

# ---------- sources ----------
_img = {}
def load(p):
    if p not in _img:
        im = Image.open(path(p)).convert('RGB'); im.thumbnail((2200, 2200), Image.LANCZOS); _img[p] = im
    return _img[p]
def video_frame(src, t):
    d = path(src['frames']); n = int((src.get('offset', 0) + t) * FPS) + 1
    files = src.get('_n') or len(glob.glob(d + '/*.jpg')); src['_n'] = files
    n = min(max(n, 1), files)
    return Image.open(f'{d}/{n:04d}.jpg').convert('RGB')
def source_img(src, t):
    if isinstance(src, str): return load(src), True
    if 'frames' in src: return video_frame(src, t), False
    return load(src['img']), True
def crop_fill(im, pw, ph, u, zoom=(1.0, 1.08), pan=0.0, focus=(0.5, 0.5)):
    iw, ih = im.size; z = zoom[0] + (zoom[1] - zoom[0]) * u; ar = pw / ph
    cw = iw; ch = iw / ar
    if ch > ih: ch = ih; cw = ih * ar
    cw /= z; ch /= z
    cx = iw * focus[0] + pan * (iw - cw) / 2 * (u * 2 - 1); cy = ih * focus[1]
    cx = min(max(cx, cw / 2), iw - cw / 2); cy = min(max(cy, ch / 2), ih - ch / 2)
    return np.array(im.resize((pw, ph), Image.BILINEAR, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)))

# ---------- background ----------
LW, LH = W // 6, H // 6
_yy, _xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
def lights(t, mode):
    cols = {'a': [COL['a'], (150, 60, 60)], 'b': [COL['b'], (255, 140, 40)], 'both': [COL['a'], COL['b']]}[mode]
    l = np.zeros((LH, LW, 3), np.float32) + np.array([9, 10, 16], np.float32)
    for k, col in enumerate(cols + [(110, 80, 255)]):
        amp = 0.22 if k < 2 else 0.10
        cx = LW * (0.5 + 0.40 * math.sin(t * 0.37 + k * 2.1)); cy = LH * (0.5 + 0.42 * math.sin(t * 0.29 + k * 1.3 + 1))
        g = np.exp(-(((_xx - cx) / (LW * 0.55)) ** 2 + ((_yy - cy) / (LH * 0.30)) ** 2) / 2)
        l += g[..., None] * np.array(col, np.float32) * amp
    return cv2.resize(np.clip(l, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
@lru_cache(1)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = ((xx - W / 2) / (W / 2)) ** 2 * 0.6 + ((yy - H / 2) / (H / 2)) ** 2 * 0.8
    return np.repeat((np.clip(r - 0.25, 0, 1) ** 1.4 * 120).astype(np.uint8)[..., None], 3, 2)
NOISE = [np.random.RandomState(i).randint(0, 10, (H, W, 1), dtype=np.uint8).repeat(3, 2) for i in range(4)]
@lru_cache(1)
def grid():
    g = np.zeros((H, W, 4), np.uint8)
    for x in range(0, W, 60): g[:, x, :3] = 255; g[:, x, 3] = 10
    for y in range(0, H, 60): g[y, :, :3] = 255; g[y, :, 3] = 10
    return g

@lru_cache(1)
def header():
    parts = P['title']  # [[text, colorkey|rgb], ...]
    f = font(104); d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    tw = sum(d.textlength(t, font=f) for t, _ in parts)
    im = Image.new('RGBA', (W, 220), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = (W - tw) / 2
    for t, c in parts:
        c = COL.get(c, WHITE) if isinstance(c, str) else tuple(c)
        d.text((x, 115), t, font=f, fill=c, anchor='lm', stroke_width=6, stroke_fill=(0, 0, 0)); x += d.textlength(t, font=f)
    return np.array(im)

@lru_cache(16)
def badge(text, side):
    col = COL[side]; f = font(40); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); tw = d.textlength(text, font=f)
    bw, bh = int(tw + 54), 66; im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=14, fill=col + (255,))
    d.text((bw / 2, bh / 2 + 1), text, font=f, fill=(15, 15, 20), anchor='mm'); return np.array(im)

# ---------- 3D card ----------
@lru_cache(16)
def card_masks(pw, ph, bw=8, r=30):
    def m(off, rr):
        im = Image.new('L', (pw, ph), 0); ImageDraw.Draw(im).rounded_rectangle((off, off, pw - 1 - off, ph - 1 - off), radius=rr, fill=255)
        return np.array(im).astype(np.float32) / 255
    gy, gx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    return m(0, r), m(bw, r - bw), (gx / pw * 0.9 + gy / ph * 0.5)
def make_card(src, pw, ph, u, t, side, label=None, pan=0.0, focus=(0.5, 0.5), phase=0.0):
    outer, inner, G = card_masks(pw, ph); col = COL[side]
    im, still = source_img(src, t)
    fr = crop_fill(im, pw, ph, u, (1.0, 1.08) if still else (1.0, 1.0), pan if still else 0.0, focus).astype(np.float32)
    pos = ((t * 0.5 + phase) % 2.8) - 0.6; fr += (np.exp(-((G - pos) / 0.06) ** 2) * 70)[..., None]
    ring = (outer - inner)[..., None]; out = fr * inner[..., None] + np.array(col, np.float32) * ring
    rgba = np.dstack([np.clip(out, 0, 255), outer * 255]).astype(np.uint8)
    if label:
        b = badge(label, side); h, w = b.shape[:2]; x, y = 24, 24
        s = b[..., 3:4].astype(np.float32) / 255; reg = rgba[y:y + h, x:x + w, :3].astype(np.float32)
        rgba[y:y + h, x:x + w, :3] = (reg + (b[..., :3] - reg) * s).astype(np.uint8)
    return rgba
def project(rgba, cx, cy, ay, ax, scale):
    ph, pw = rgba.shape[:2]; fl = 1800.0; pts = []
    for (x, y) in ((-pw / 2, -ph / 2), (pw / 2, -ph / 2), (pw / 2, ph / 2), (-pw / 2, ph / 2)):
        x1 = x * math.cos(ay); z = x * math.sin(ay); y1 = y * math.cos(ax) - z * math.sin(ax); z = y * math.sin(ax) + z * math.cos(ax)
        s = fl / (fl + z) * scale; pts.append((cx + x1 * s, cy + y1 * s))
    pts = np.array(pts, np.float32); mn = np.floor(pts.min(0)) - 4; mx = np.ceil(pts.max(0)) + 4
    M = cv2.getPerspectiveTransform(np.array([[0, 0], [pw, 0], [pw, ph], [0, ph]], np.float32), pts - mn)
    out = cv2.warpPerspective(rgba, M, (int(mx[0] - mn[0]), int(mx[1] - mn[1])), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    return out, int(mn[0]), int(mn[1])
def draw_card(c, rgba, cx, cy, ay, ax, scale, side, reflect=False):
    out, x, y = project(rgba, cx, cy, ay, ax, scale); oh, ow = out.shape[:2]
    sm = cv2.resize(out[..., 3], (max(ow // 4, 1), max(oh // 4, 1)))
    g = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 10), (ow, oh)); gl = np.zeros_like(out); gl[..., :3] = COL[side]
    gl[..., 3] = (g.astype(np.float32) * 0.55).astype(np.uint8); paste(c, gl, x, y)
    sh = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 6), (ow, oh)); sd = np.zeros_like(out); sd[..., 3] = (sh * 0.5).astype(np.uint8)
    paste(c, sd, x + 8, y + 30); paste(c, out, x, y)
    if reflect:
        R = cv2.GaussianBlur(cv2.flip(out, 0)[:90].copy(), (0, 0), 1.6)
        R[..., 3] = (R[..., 3].astype(np.float32) * np.linspace(0.28, 0, 90)[:, None]).astype(np.uint8); paste(c, R, x, y + oh + 4)
    return x, y, ow, oh

@lru_cache(2)
def vs_coin():
    im = Image.new('RGBA', (170, 170), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 165, 165), fill=(12, 14, 22, 255), outline=WHITE + (255,), width=6)
    d.ellipse((18, 18, 151, 151), outline=COL['both'] + (255,), width=4)
    d.text((85, 88), "VS", font=font(74), fill=COL['both'], anchor='mm'); return np.array(im)
def draw_vs(c, t, lt, cy):
    s = back(lt / 0.45); sz = int(170 * max(s, 0.01) * (1 + 0.04 * math.sin(t * 3)))
    ph = (t * 1.1) % 1.0; r = int(90 + 80 * ph); reg = c[cy - 190:cy + 190, W // 2 - 190:W // 2 + 190]; ov = reg.copy()
    cv2.circle(ov, (190, 190), r, COL['both'], 4, cv2.LINE_AA); cv2.addWeighted(ov, (1 - ph) * 0.7, reg, 1 - (1 - ph) * 0.7, 0, reg)
    if sz > 8: im = cv2.resize(vs_coin(), (sz, sz), interpolation=cv2.INTER_AREA); paste(c, im, W // 2 - sz // 2, cy - sz // 2)

# ---------- overlays ----------
@lru_cache(64)
def chip(text, side):
    col = COL[side]; f = font(56); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); tw = d.textlength(text, font=f)
    bw, bh, Pd = int(tw + 80), 96, 44
    g = Image.new('RGBA', (bw + 2 * Pd, bh + 2 * Pd), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((Pd, Pd, Pd + bw - 1, Pd + bh - 1), radius=18, fill=col + (150,)); g = g.filter(ImageFilter.GaussianBlur(16))
    im = Image.new('RGBA', g.size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((Pd, Pd, Pd + bw - 1, Pd + bh - 1), radius=18, fill=(12, 13, 20, 240), outline=col + (255,), width=5)
    d.rounded_rectangle((Pd, Pd, Pd + 14, Pd + bh - 1), radius=7, fill=col + (255,))
    d.text((Pd + bw / 2 + 7, Pd + bh / 2 + 2), text, font=f, fill=WHITE, anchor='mm')
    return np.array(Image.alpha_composite(g, im))
def draw_chips(c, chips, lt, y0, scene_len):
    act = [(ch, ch['_t']) for ch in chips if ch['_t'] <= lt]
    if not act: return
    keep = 3; act = act[-keep:] if len(act) > keep else act
    items = []
    for ch, a in act:
        im = chip(ch['text'], ch.get('side', 'both')); s = back((lt - a) / 0.3)
        if scene_len - lt < 0.18: s *= max((scene_len - lt) / 0.18, 0.01)
        items.append((im, max(s, 0.01)))
    rows = [[]]; ws = 0
    for it in items:
        w = it[0].shape[1] - 60
        if ws + w > 1030 and rows[-1]: rows.append([]); ws = 0
        rows[-1].append(it); ws += w
    for ri, row in enumerate(rows):
        tw = sum(i[0].shape[1] - 60 for i in row); x = (W - tw) // 2; y = y0 + ri * 118
        for im, s in row:
            w = im.shape[1] - 60; im2 = scaled(im, s)
            paste(c, im2, x + w // 2 - im2.shape[1] // 2 + 30 - 30, y - im2.shape[0] // 2); x += w

@lru_cache(256)
def counter_img(txt, side, size):
    return text_rgba(txt, size, COL[side], stroke=7, glow=COL[side])
@lru_cache(64)
def label_img(txt, size=48):
    return text_rgba(txt, size, WHITE, stroke=6)
def fmt_num(v, dec):
    s = f"{v:,.{dec}f}".replace(',', 'X').replace('.', ',').replace('X', '.'); return s
def draw_counter(c, o, lt, y):
    a = o['_t']
    if lt < a: return
    u = ease((lt - a) / o.get('dur', 0.9)); v = o['value'] * u
    txt = o.get('prefix', '') + fmt_num(v, o.get('decimals', 0)) + o.get('suffix', '')
    im = counter_img(txt, o.get('side', 'both'), o.get('size', 190)); s = back((lt - a) / 0.35)
    im2 = scaled(im, max(s, 0.01)); paste(c, im2, W // 2 - im2.shape[1] // 2, y - im2.shape[0] // 2)
    if o.get('label'):
        lb = label_img(o['label'], 50); al = ease((lt - a - 0.15) / 0.3)
        paste(c, lb, W // 2 - lb.shape[1] // 2, y + im.shape[0] // 2 - 70, alpha=al)

@lru_cache(32)
def stamp_img(txt, side, size):
    return text_rgba(txt, size, COL[side], stroke=10, glow=(0, 0, 0))
def draw_stamp(c, o, lt, cy):
    a = o['_t']
    if lt < a: return 0
    x = (lt - a) / 0.28; s = 2.4 - 1.4 * ease(x)
    im = stamp_img(o['text'], o.get('side', 'both'), o.get('size', 150))
    M = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), o.get('rot', -5), s)
    big = (int(im.shape[1] * 1.3), int(im.shape[0] * 2.2)); M[0, 2] += (big[0] - im.shape[1]) / 2; M[1, 2] += (big[1] - im.shape[0]) / 2
    r = cv2.warpAffine(im, M, big, flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    paste(c, r, W // 2 - big[0] // 2, cy - big[1] // 2, alpha=min(1, x * 2.5))
    return max(0, 1 - (lt - a) / 0.25)  # shake/flash amount

@lru_cache(8)
def ping_panel(side, img, value):
    im = Image.open(path(img)).convert('RGB'); im = im.resize((int(im.width * 2.2), int(im.height * 2.2)), Image.LANCZOS)
    col = COL[side]; pw = 470; ph = 360
    pnl = Image.new('RGBA', (pw, ph), (0, 0, 0, 0)); d = ImageDraw.Draw(pnl)
    d.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=26, fill=(12, 13, 20, 235), outline=col + (255,), width=6)
    d.text((pw / 2, 52), P['sides'][side]['name'], font=font(48), fill=col, anchor='mm')
    im.thumbnail((pw - 60, 130)); pnl.paste(im, ((pw - im.width) // 2, 92))
    d.text((pw / 2, 290), value, font=font(96), fill=WHITE, anchor='mm', stroke_width=5, stroke_fill=(0, 0, 0))
    return np.array(pnl)
def draw_ping(c, o, lt, y):
    a = o['_t']
    for k, (side, img, val) in enumerate(o['items']):
        s = back((lt - a - k * 0.25) / 0.35)
        if s <= 0.01: continue
        im = scaled(ping_panel(side, img, val), s); cx = W // 2 + (-260 if k == 0 else 260)
        paste(c, im, cx - im.shape[1] // 2, y - im.shape[0] // 2)

def draw_timeline(c, o, lt, y):
    a = o['_t']; u = ease((lt - a) / 1.1)
    if lt < a: return
    x0, x1 = 150, 930; xm = x0 + (x1 - x0) * u
    cv2.line(c, (x0, y), (x1, y), (60, 62, 75), 14, cv2.LINE_AA)
    cv2.line(c, (x0, y), (int(xm), y), COL['both'], 14, cv2.LINE_AA)
    for k, (lab, side) in enumerate(o['points']):
        px = x0 if k == 0 else x1
        if k == 1 and u < 0.98: continue
        cv2.circle(c, (px, y), 26, COL[side], -1, cv2.LINE_AA); cv2.circle(c, (px, y), 26, WHITE, 4, cv2.LINE_AA)
        lb = label_img(lab, 70); paste(c, lb, px - lb.shape[1] // 2, y - 150)
        sd = label_img(P['sides'][side]['name'], 44); paste(c, sd, px - sd.shape[1] // 2, y + 20)
    if u > 0.3:
        mid = counter_img(o['middle'], 'both', 130); al = ease((u - 0.3) / 0.4)
        paste(c, mid, W // 2 - mid.shape[1] // 2, y + 70, alpha=al)

def draw_progress(c, t):
    px = int(W * min(t / DUR, 1)); c[H - 20:H - 6, :px] = COL['both']

# ---------- subtitles ----------
def strip_punct(w): return re.sub(r'[,.?!:;“”"…]', '', w)
@lru_cache(32)
def sub_img(words, k, side):
    hi = COL[side]
    for sz in (96, 88, 80, 72, 64):
        f = font(sz); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); sp = d.textlength(' ', font=f)
        tw = sum(d.textlength(w, font=f) for w in words) + sp * (len(words) - 1)
        if tw <= W - 90: break
    im = Image.new('RGBA', (W, 260), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = (W - tw) / 2
    for i, w in enumerate(words):
        cfill = hi if i == k else (WHITE if i < k else (215, 218, 228))
        d.text((x, 130), w, font=f, fill=cfill, anchor='lm', stroke_width=9, stroke_fill=(0, 0, 0)); x += d.textlength(w, font=f) + sp
    return np.array(im)
def draw_sub(c, t, k, side, y):
    s = SENT[k]; ws = s['words']
    for gi, (g0, g1) in enumerate(s['groups']):
        a = ws[g0]['s']; e = ws[g1]['e']
        nxt = s['groups'][gi + 1] if gi + 1 < len(s['groups']) else None
        e2 = ws[nxt[0]]['s'] if nxt else min(e + 0.35, B[k + 1])
        if a - 0.05 <= t < e2:
            words = tuple(strip_punct(ws[i]['w']) for i in range(g0, g1 + 1))
            kk = 0
            for i in range(g0, g1 + 1):
                if t >= ws[i]['s']: kk = i - g0
            if t > e: kk = len(words)
            im = sub_img(words, kk, side); al = ease((t - a + 0.05) / 0.12); yo = int((1 - al) * 24)
            paste(c, im, 0, y - 130 + yo, alpha=al); return

# ---------- scene frame ----------
LAY = P.get('layout', {})
SPLIT_A, SPLIT_B, SPLIT_VS = 560, 1150, 855
SINGLE_Y = 640; INFO_Y = 1075; SUB_Y = 1560
def resolve(k):
    sc = SC[k]
    for o in sc.get('overlays', []):
        o['_t'] = word_time(k, o.get('at', 0.3))
    return sc
for k in range(N): resolve(k)

def scene_frame(t, k):
    sc = SC[k]; t0, t1 = B[k], B[k + 1]; lt = t - t0; L = t1 - t0; u = min(max(lt / L, 0), 1); f = int(t * FPS)
    mode = sc.get('mode', 'both'); lay = sc['layout']
    c = lights(t, mode); c = cv2.add(c, np.zeros_like(c))
    paste(c, grid(), 0, 0)
    en = ease(lt / 0.45); shake = 0.0
    ovs = sc.get('overlays', [])
    if lay in ('split', 'hook'):
        pw, ph = 1000, 462
        for j, (side, cy) in enumerate((('a', SPLIT_A), ('b', SPLIT_B))):
            src = sc[side]; sg = -1 if j == 0 else 1
            delay = 0.0 if lay == 'split' else j * 0.22
            ej = ease((lt - delay) / 0.4) if lay == 'hook' else en
            if lay == 'hook' and lt < delay: continue
            dx = sg * (1 - ej) * 1000
            ay = math.radians(sg * -7 * math.sin(2 * math.pi * t / 6 + j) + sg * 35 * (1 - ej)); ax = math.radians(2.5 * math.sin(2 * math.pi * t / 7 + j))
            card = make_card(src, pw, ph, u, lt, side, P['sides'][side]['name'], pan=0.5 * -sg, phase=j * 1.3)
            draw_card(c, card, W // 2 + dx, cy, ay, ax, 1.0, side)
            if lay == 'hook' and 0 <= lt - delay < 0.18: shake = max(shake, 1 - (lt - delay) / 0.18)
        draw_vs(c, t, lt - (0.45 if lay == 'hook' else 0), SPLIT_VS)
    elif lay in ('single', 'tall'):
        side = sc.get('side', 'a'); src = sc['img']
        pw, ph = (1000, 462) if lay == 'single' else (1000, 600)
        cy = SINGLE_Y if lay == 'single' else SINGLE_Y + 30
        sg = 1 if k % 2 == 0 else -1
        dx = sg * (1 - en) * 600; ay = math.radians(7 * math.sin(2 * math.pi * t / 5) + sg * -32 * (1 - en)); ax = math.radians(3 * math.sin(2 * math.pi * t / 7))
        card = make_card(src, pw, ph, u, lt, side, sc.get('label', P['sides'][side]['name']), pan=0.6 * sg, focus=tuple(sc.get('focus', (0.5, 0.5))), phase=0.4)
        draw_card(c, card, W // 2 + dx, cy, ay, ax, 1.0, side, reflect=True)
    paste(c, header(), 0, 30)
    info_y = INFO_Y + (60 if lay == 'tall' else 0)
    chips = [o for o in ovs if o['type'] == 'chip']
    counters = [o for o in ovs if o['type'] == 'counter']
    for i, o in enumerate(counters):
        yy = info_y + (i * 230 if len(counters) > 1 else 40) - (60 if len(counters) > 1 else 0)
        if lay in ('split', 'hook'): yy = SPLIT_VS
        draw_counter(c, o, lt, yy)
    for o in ovs:
        if o['type'] in ('ping', 'metric'): draw_ping(c, o, lt, info_y + 40)
        if o['type'] == 'timeline': draw_timeline(c, o, lt, info_y + 40)
    chip_y = (1445 if lay in ('split', 'hook') else (info_y + 40 if not counters and not any(o['type'] in ('ping', 'metric', 'timeline') for o in ovs) else 1400))
    if chips: draw_chips(c, chips, lt, chip_y, L)
    for o in ovs:
        if o['type'] == 'stamp':
            cy = {'split': SPLIT_VS, 'hook': SPLIT_VS}.get(lay, SINGLE_Y)
            shake = max(shake, draw_stamp(c, o, lt, o.get('y', cy)))
    draw_sub(c, t, k, sc.get('sub', mode if mode != 'both' else 'both'), SUB_Y)
    cv2.add(c, NOISE[f % 4], dst=c); draw_progress(c, t); cv2.subtract(c, vignette(), dst=c)
    if shake > 0:
        dx = int(18 * shake * math.sin(t * 90)); dy = int(14 * shake * math.cos(t * 77))
        c = np.roll(np.roll(c, dx, 1), dy, 0); c = cv2.add(c, np.full_like(c, int(55 * shake)))
    return c

XF = 0.26
def frame(t, k):
    lt = t - B[k]; fr = scene_frame(t, k)
    if k > 0 and lt < XF:
        a = ease(lt / XF); g = scene_frame(t, k - 1)
        z = 1 + 0.10 * (1 - a); M = np.array([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]], np.float32)
        fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        fr = cv2.addWeighted(g, 1 - a, fr, a, 0)
        kb = int(80 * (1 - a)) | 1
        if kb > 3: fr = cv2.blur(fr, (kb, 1))
        dx = int(30 * (1 - a))
        if dx > 0: fr[..., 0] = np.roll(fr[..., 0], dx, 1); fr[..., 2] = np.roll(fr[..., 2], -dx, 1)
        fr = cv2.add(fr, np.full_like(fr, int(60 * (1 - a))))
    if t < 0.15: fr = (fr * (t / 0.15)).astype(np.uint8)
    if DUR - t < 0.6: fr = (fr * max((DUR - t) / 0.6, 0)).astype(np.uint8)
    return fr

def render(k):
    f0 = round(B[k] * FPS); f1 = round(B[k + 1] * FPS)
    tmp = f'{OUT}/s{k:02d}.tmp.mp4'; fin = f'{OUT}/s{k:02d}.mp4'
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-crf', '21', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-f', 'mp4', tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fn in range(f0, f1): p.stdin.write(np.ascontiguousarray(frame(fn / FPS, k)).tobytes())
    p.stdin.close(); rc = p.wait()
    if rc == 0: os.replace(tmp, fin)
    return k, rc

if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[2] == 'test':
        ks = [int(x) for x in sys.argv[3:]] or list(range(N)); ims = []
        for k in ks:
            t = B[k] + (B[k + 1] - B[k]) * 0.72; Image.fromarray(frame(t, k)).save(f'{OUT}/test_{k:02d}.jpg', quality=88)
            ims.append(Image.open(f'{OUT}/test_{k:02d}.jpg').resize((360, 640)))
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
        s = Image.new('RGB', (360 * cols, 640 * rows))
        for i, im in enumerate(ims): s.paste(im, ((i % cols) * 360, (i // cols) * 640))
        s.save(f'{OUT}/contact.jpg', quality=85); print('contact', f'{OUT}/contact.jpg'); sys.exit()
    with Pool(P.get('workers', 2)) as pool:
        for r in pool.imap_unordered(render, range(N)): print(r, flush=True)
    with open(f'{OUT}/list.txt', 'w') as fh:
        for k in range(N): fh.write(f"file 's{k:02d}.mp4'\n")
    json.dump({'B': B, 'DUR': DUR, 'events': [[B[k] + o['_t'], o['type']] for k in range(N) for o in SC[k].get('overlays', [])]},
              open(f'{OUT}/timeline.json', 'w'))
    print('scenes done', DUR)
