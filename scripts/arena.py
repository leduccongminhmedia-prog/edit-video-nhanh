"""ARENA style: A-vs-B comparison as a best-of-N match.
Full-width image bands, tactical HUD, live scoreboard, round cards with 3D flip,
3D camera fly-through tunnel and 3D carousel (own perspective engine, no browser).

usage: python3 arena.py project.json [test k1 k2 ...]
"""
import sys, os, json, math, re, subprocess, glob, unicodedata
from functools import lru_cache
from multiprocessing import Pool
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
cv2.setNumThreads(1)

W, H = 1080, 1920
P = json.load(open(sys.argv[1], encoding='utf-8')); FPS = P.get('fps', 30)
BASE = os.path.dirname(os.path.abspath(sys.argv[1]))
def path(p): return p if os.path.isabs(p) else os.path.join(BASE, p)
OUT = path(P.get('workdir', 'render')); os.makedirs(OUT, exist_ok=True)
AL = json.load(open(path(P['align']), encoding='utf-8')); SENT = AL['sentences']; N = len(SENT)
FONT = P.get('font', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
COL = {k: tuple(v['color']) for k, v in P['sides'].items()}; COL['both'] = tuple(P.get('accent', [235, 240, 255]))
NAME = {k: v['name'] for k, v in P['sides'].items()}
WHITE = (255, 255, 255); HUD = (200, 220, 255)
B = [0.0] + [(SENT[k]['end'] + SENT[k + 1]['start']) / 2 for k in range(N - 1)] + [SENT[-1]['end'] + P.get('tail', 1.6)]
DUR = B[-1]; SC = P['scenes']; assert len(SC) == N, (len(SC), N)
NROUNDS = P.get('rounds', 5)

def font(sz): return ImageFont.truetype(FONT, sz)
def clamp(x, a=0, b=1): return min(max(x, a), b)
def ease(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def back(x, c1=1.8): x = clamp(x); c3 = c1 + 1; return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def norm(s): return re.sub(r'[^\wÀ-ỹ]', '', unicodedata.normalize('NFC', s.lower()))
def word_time(k, key):
    if isinstance(key, (int, float)): return float(key)
    ws = [norm(w['w']) for w in SENT[k]['words']]; kk = [norm(x) for x in key.split()]
    for i in range(len(ws) - len(kk) + 1):
        if ws[i:i + len(kk)] == kk: return SENT[k]['words'][i]['s'] - B[k]
    print('WARN keyword', k, key); return 0.3
for k, sc in enumerate(SC):
    for o in sc.get('overlays', []): o['_t'] = word_time(k, o.get('at', 0.2)); o['_abs'] = B[k] + o['_t']
RESULTS = sorted([(o['_abs'], o['side']) for sc in SC for o in sc.get('overlays', []) if o['type'] == 'result'])
ROUNDSTART = sorted([(B[k], sc['round']) for k, sc in enumerate(SC) if sc['layout'] == 'round'])
BOOSTS = sorted([(o['_abs'], o['side'], o['to'], o.get('dur', 1.6)) for sc in SC for o in sc.get('overlays', []) if o['type'] == 'boost'])
def score_at(t):
    s = {'a': 0, 'b': 0}; last = None
    for ta, side in RESULTS:
        if ta <= t: s[side] += 1; last = (ta, side)
    for ta, side, to, d in BOOSTS:
        if ta <= t:
            u = clamp((t - ta) / d); u = 1 - (1 - u) ** 2.2; s[side] = int(round(s[side] + (to - s[side]) * u)); last = None
    return s, last
def boost_active(t):
    for ta, side, to, d in BOOSTS:
        if ta <= t < ta + d + 0.6: return side, (t - ta)
    return None
def round_at(t):
    r = 0
    for ts, n in ROUNDSTART:
        if ts <= t: r = n
    return r

# ---------- raster helpers ----------
def paste(c, a, x, y, alpha=1.0):
    h, w = a.shape[:2]; x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0 or alpha <= 0: return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x]; al = s[..., 3:4].astype(np.float32) * (alpha / 255)
    r = c[y0:y1, x0:x1].astype(np.float32)
    c[y0:y1, x0:x1] = (r + (s[..., :3].astype(np.float32) - r) * al).astype(np.uint8)
def scaled(a, s):
    if abs(s - 1) < 0.01: return a
    return cv2.resize(a, (max(int(a.shape[1] * s), 1), max(int(a.shape[0] * s), 1)), interpolation=cv2.INTER_LINEAR)
@lru_cache(512)
def txt(text, size, fill=WHITE, stroke=0, sfill=(0, 0, 0), glow=None, pad=30, outline=False):
    f = font(size); d = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=max(stroke, 3 if outline else 0))
    w, h = r - l + 2 * pad, b - t + 2 * pad; im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad - l, pad - t), text, font=f, fill=glow + (220,), stroke_width=stroke + 8, stroke_fill=glow + (220,))
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(20)))
    if outline:
        m1 = Image.new('L', (w, h), 0); ImageDraw.Draw(m1).text((pad - l, pad - t), text, font=f, fill=255, stroke_width=3)
        m2 = Image.new('L', (w, h), 0); ImageDraw.Draw(m2).text((pad - l, pad - t), text, font=f, fill=255)
        ring = np.clip(np.array(m1).astype(int) - np.array(m2).astype(int), 0, 255).astype(np.uint8)
        o = np.zeros((h, w, 4), np.uint8); o[..., :3] = fill; o[..., 3] = ring
        return np.array(Image.alpha_composite(im, Image.fromarray(o)))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    return np.array(im)

_img = {}
def load(p):
    if p not in _img:
        im = Image.open(path(p)).convert('RGB'); im.thumbnail((2200, 2200), Image.LANCZOS); _img[p] = im
    return _img[p]
def src_img(src, t):
    if isinstance(src, dict) and 'frames' in src:
        d = path(src['frames']); n = src.get('_n') or len(glob.glob(d + '/*.jpg')); src['_n'] = n
        i = min(max(int((src.get('offset', 0) + t) * FPS) + 1, 1), n)
        return Image.open(f'{d}/{i:04d}.jpg').convert('RGB'), False
    return load(src if isinstance(src, str) else src['img']), True
def cover(im, w, h, u=0.0, zoom=(1.0, 1.12), pan=(0.0, 0.0), focus=(0.5, 0.5)):
    iw, ih = im.size; z = zoom[0] + (zoom[1] - zoom[0]) * u; ar = w / h
    cw, ch = (iw, iw / ar) if iw / ar <= ih else (ih * ar, ih)
    cw /= z; ch /= z
    cx = iw * focus[0] + pan[0] * (iw - cw) / 2 * (2 * u - 1); cy = ih * focus[1] + pan[1] * (ih - ch) / 2 * (2 * u - 1)
    cx = clamp(cx, cw / 2, iw - cw / 2); cy = clamp(cy, ch / 2, ih - ch / 2)
    return np.array(im.resize((w, h), Image.BILINEAR, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)))

# ---------- 3D engine (perspective quads, painter's order) ----------
FOCAL = 1100.0
def rot(v, rx, ry, rz):
    x, y, z = v
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return (x, y, z)
def draw_quad(c, tex, center, w, h, rx=0, ry=0, rz=0, cam=(0, 0, 0), cam_ry=0.0, fog=None, alpha=1.0, cx0=W / 2, cy0=H / 2):
    """tex: HxWx3 or 4 uint8. center/cam in world units (px). returns depth or None"""
    pts = []
    for (u, v) in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        p = rot((u, v, 0), rx, ry, rz); p = (p[0] + center[0] - cam[0], p[1] + center[1] - cam[1], p[2] + center[2] - cam[2])
        p = rot(p, 0, -cam_ry, 0)
        if p[2] < 40: return None
        s = FOCAL / p[2]; pts.append((cx0 + p[0] * s, cy0 + p[1] * s))
    pts = np.array(pts, np.float32); mn = np.floor(pts.min(0)) - 2; mx = np.ceil(pts.max(0)) + 2
    if mx[0] < 0 or mx[1] < 0 or mn[0] > W or mn[1] > H: return None
    mn = np.maximum(mn, [-W, -H]); mx = np.minimum(mx, [2 * W, 2 * H])
    bw, bh = int(mx[0] - mn[0]), int(mx[1] - mn[1])
    if bw < 2 or bh < 2 or bw * bh > 9e6: return None
    th, tw = tex.shape[:2]
    if tex.shape[2] == 3: tex = np.dstack([tex, np.full((th, tw), 255, np.uint8)])
    M = cv2.getPerspectiveTransform(np.array([[0, 0], [tw, 0], [tw, th], [0, th]], np.float32), (pts - mn).astype(np.float32))
    out = cv2.warpPerspective(tex, M, (bw, bh), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = alpha
    if fog is not None:
        depth = center[2] - cam[2]; a *= clamp(1 - (depth - fog[0]) / (fog[1] - fog[0]))
    paste(c, out, mn[0], mn[1], alpha=a)
    return True
@lru_cache(64)
def framed(p, side, w=640, h=296, border=6):
    im = cover(load(p), w, h); out = np.zeros((h, w, 4), np.uint8); out[..., :3] = im; out[..., 3] = 255
    col = COL.get(side, WHITE); out[:border, :, :3] = col; out[-border:, :, :3] = col; out[:, :border, :3] = col; out[:, -border:, :3] = col
    return out

def scene_tunnel(c, t, lt, L, sc):
    imgs = sc['imgs']; n = len(imgs); speed = sc.get('speed', 1300); sp = 560
    z_cam = lt * speed + sc.get('z0', 0)
    quads = []
    for i in range(n * 3):
        p, side = imgs[i % n]; z = 700 + i * sp
        lr = -1 if i % 2 == 0 else 1
        quads.append((z, (lr * 360, -40 + 90 * ((i // 2) % 2), z), lr, p, side))
    for z, ctr, lr, p, side in sorted(quads, key=lambda q: -q[0]):
        d = z - z_cam
        if d < 60 or d > 6000: continue
        draw_quad(c, framed(p, side), ctr, 760, 351, ry=math.radians(lr * 52), cam=(0, 0, z_cam), fog=(2400, 5200))
    # floor/ceiling speed lines
    ov = np.zeros_like(c)
    for i in range(26):
        z = ((i * 260 - z_cam) % 5200) + 80; s = FOCAL / z
        for yy, cc in ((520, COL['a']), (-520, COL['b'])):
            x0 = W / 2 - 900 * s; x1 = W / 2 + 900 * s; y = H / 2 + yy * s
            cv2.line(ov, (int(x0), int(y)), (int(x1), int(y)), cc, max(1, int(3 * s)), cv2.LINE_AA)
    cv2.add(c, (ov * 0.5).astype(np.uint8), dst=c)

def scene_carousel(c, t, lt, L, sc):
    imgs = sc['imgs']; n = len(imgs); R = 640; ang0 = lt * sc.get('spin', 0.38) + 0.4 - 0.5 * (1 - ease(lt / 1.2))
    en = 1 - (1 - clamp(lt / 0.9)) ** 4; items = []
    for i, (p, side) in enumerate(imgs):
        a = ang0 + i * 2 * math.pi / n; x = R * math.sin(a); z = R * math.cos(a)
        items.append((z, x, a, p, side))
    for z, x, a, p, side in sorted(items, key=lambda q: q[0]):
        zz = 1750 - z + (1 - en) * 2500
        draw_quad(c, framed(p, side), (x, sc.get('cy', -120), zz), 700, 324, ry=a, cam=(0, 0, 0), alpha=0.45 + 0.55 * clamp((z + R) / (2 * R)))

# ---------- background & HUD ----------
LW, LH = W // 8, H // 8
_yy, _xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
def background(t, mode):
    base = np.zeros((LH, LW, 3), np.float32) + np.array([7, 8, 13], np.float32)
    cols = {'a': [COL['a']], 'b': [COL['b']], 'both': [COL['a'], COL['b']]}[mode]
    for k, col in enumerate(cols):
        cx = LW * (0.2 + 0.6 * k + 0.15 * math.sin(t * 0.4 + k)); cy = LH * (0.35 + 0.3 * math.sin(t * 0.3 + k * 2))
        g = np.exp(-(((_xx - cx) / (LW * 0.5)) ** 2 + ((_yy - cy) / (LH * 0.35)) ** 2) / 2)
        base += g[..., None] * np.array(col, np.float32) * 0.16
    # diagonal light streaks
    st = ((np.sin((_xx * 0.9 + _yy * 0.5) * 0.12 - t * 1.6) + 1) / 2) ** 24 * 26
    base += st[..., None]
    return cv2.resize(np.clip(base, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
NOISE = [np.random.RandomState(i).randint(0, 12, (H, W, 1), dtype=np.uint8).repeat(3, 2) for i in range(4)]
@lru_cache(1)
def scanlines():
    s = np.zeros((H, W, 3), np.uint8); s[::4] = 10; return s
@lru_cache(1)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = ((xx - W / 2) / (W / 2)) ** 2 * 0.55 + ((yy - H / 2) / (H / 2)) ** 2 * 0.75
    return np.repeat((np.clip(r - 0.3, 0, 1) ** 1.5 * 130).astype(np.uint8)[..., None], 3, 2)
def hud(c, t):
    m = 34; L = 60; col = HUD
    for (x, y, dx, dy) in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
        cv2.line(c, (x, y), (x + dx * L, y), col, 3, cv2.LINE_AA); cv2.line(c, (x, y), (x, y + dy * L), col, 3, cv2.LINE_AA)
    rec = txt('REC', 30, (255, 70, 70));
    if int(t * 2) % 2 == 0: cv2.circle(c, (m + 30, H - m - 92), 9, (255, 60, 60), -1, cv2.LINE_AA)
    paste(c, rec, m + 30, H - m - 92 - rec.shape[0] // 2)
    tc = f"{int(t // 60):02d}:{int(t % 60):02d}:{int((t % 1) * 30):02d}"
    im = txt(tc, 30, col); paste(c, im, W - m - 30 - im.shape[1], H - m - 92 - im.shape[0] // 2)

# ---------- scoreboard ----------
@lru_cache(64)
def sb_side(side, w=360, h=104):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); col = COL[side]
    if side == 'a': d.polygon([(0, 0), (w, 0), (w - 30, h), (0, h)], fill=(14, 15, 22, 235)); d.rectangle((0, 0, 10, h), fill=col + (255,))
    else: d.polygon([(30, 0), (w, 0), (w, h), (0, h)], fill=(14, 15, 22, 235)); d.rectangle((w - 10, 0, w, h), fill=col + (255,))
    d.text((w / 2, h / 2 + 2), NAME[side], font=font(50), fill=col, anchor='mm'); return np.array(im)
@lru_cache(256)
def digit(n, side):
    w = 110 if n < 10 else 160
    im = Image.new('RGBA', (w, 120), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, 119), fill=COL[side] + (255,)); d.text((w / 2, 62), str(n), font=font(92), fill=(12, 12, 16), anchor='mm')
    return np.array(im)
def flip_digit(c, x, y, old, new, side, p):
    """split-flap style: shrink old vertically then grow new"""
    if p >= 1 or old == new:
        im = digit(new, side)
        if side == 'b': paste(c, im, x, y)
        else: paste(c, im, x + 110 - im.shape[1], y)
        return
    if p < 0.5:
        s = math.cos(p * math.pi); im = digit(old, side)
    else:
        s = -math.cos(p * math.pi); im = digit(new, side)
    h = max(int(120 * s), 2); im2 = cv2.resize(im, (110, h)); paste(c, im2, x, y + (120 - h) // 2)
def scoreboard(c, t, y=70, appear=0.0):
    if t < appear: return
    a = ease((t - appear) / 0.5); yo = int((1 - a) * -160)
    s, last = score_at(t); prev = dict(s); p = 1.0
    if last and t - last[0] < 0.6: prev[last[1]] -= 1; p = (t - last[0]) / 0.6
    paste(c, sb_side('a'), W / 2 - 118 - 360, y + yo + 8); paste(c, sb_side('b'), W / 2 + 118, y + yo + 8)
    flip_digit(c, W // 2 - 115, y + yo, prev['a'], s['a'], 'a', p if last and last[1] == 'a' else 1)
    flip_digit(c, W // 2 + 5, y + yo, prev['b'], s['b'], 'b', p if last and last[1] == 'b' else 1)
    ba = boost_active(t)
    if ba:
        g = clamp(1 - abs(ba[1] - 0.8) / 1.2); ov = c.copy(); cv2.rectangle(ov, (W // 2, y + yo - 10), (W, y + yo + 135), COL[ba[0]], -1)
        cv2.addWeighted(ov, 0.35 * g, c, 1 - 0.35 * g, 0, c)
    # round pips
    r = round_at(t); res = [sd for ta, sd in RESULTS if ta <= t]
    for i in range(NROUNDS):
        cx = W // 2 - (NROUNDS - 1) * 22 + i * 44; cy = y + yo + 150
        col = COL[res[i]] if i < len(res) else ((255, 255, 255) if i == r - 1 else (70, 74, 90))
        cv2.circle(c, (cx, cy), 10, col, -1 if i < len(res) or i == r - 1 else 2, cv2.LINE_AA)
    if last and t - last[0] < 0.5:
        g = 1 - (t - last[0]) / 0.5; ov = c.copy(); cv2.rectangle(ov, (0, y + yo - 10), (W, y + yo + 135), COL[last[1]], -1)
        cv2.addWeighted(ov, 0.25 * g, c, 1 - 0.25 * g, 0, c)

# ---------- content blocks ----------
BAND_Y, BAND_H = 300, 860
def band(c, src, lt, L, side, y=BAND_Y, h=BAND_H, zoom=(1.0, 1.14), pan=(0.5, 0.0), focus=(0.5, 0.5), wipe=0.0):
    im, still = src_img(src, lt)
    fr = cover(im, W, h, clamp(lt / max(L, 0.1)), zoom if still else (1.0, 1.0), pan if still else (0, 0), focus)
    e = ease((lt - wipe) / 0.5)
    if e <= 0: return
    # diagonal wipe reveal
    if e < 1:
        xs = np.arange(W)[None, :] + (np.arange(h)[:, None] * 0.35); edge = (W + h * 0.35) * e
        m = (xs < edge).astype(np.float32)[..., None]; reg = c[y:y + h].astype(np.float32)
        c[y:y + h] = (reg * (1 - m) + fr * m).astype(np.uint8)
        ed = (np.abs(xs - edge) < 6)
        c[y:y + h][ed] = COL[side]
    else: c[y:y + h] = fr
    c[y:y + 6] = COL[side]; c[y + h - 6:y + h] = COL[side]
    tag = txt(NAME[side], 40, (12, 12, 16), pad=14); bw = tag.shape[1] + 20
    cv2.rectangle(c, (0, y + 6), (bw, y + 6 + tag.shape[0] - 6), COL[side], -1); paste(c, tag, 10, y + 4)

def kinetic(c, o, lt, y):
    a = o['_t']
    if lt < a: return
    lines = o['text'].split('|'); side = o.get('side', 'both'); size = o.get('size', 170)
    yy = y
    for i, ln in enumerate(lines):
        e = ease((lt - a - i * 0.12) / 0.35)
        im = txt(ln, size, COL[side] if i == o.get('hi', 0) else WHITE, stroke=6, glow=COL[side] if i == o.get('hi', 0) else None)
        if im.shape[1] > W - 60: im = scaled(im, (W - 60) / im.shape[1])
        h = im.shape[0]
        # mask reveal from below a baseline
        vis = int(h * e); yo = int((1 - e) * h * 0.6)
        if vis > 2: paste(c, im[:vis], W / 2 - im.shape[1] / 2, yy + yo)
        yy += h - 70

def tags(c, items, lt, y):
    act = [o for o in items if o['_t'] <= lt][-4:]
    if not act: return
    rows = [[]]; ws = 0
    for o in act:
        im = tag_img(o['text'], o.get('side', 'both')); w = im.shape[1]
        if ws + w > 1000 and rows[-1]: rows.append([]); ws = 0
        rows[-1].append((o, im)); ws += w + 16
    for ri, row in enumerate(rows):
        tw = sum(im.shape[1] for _, im in row) + 16 * (len(row) - 1); x = (W - tw) / 2
        for o, im in row:
            e = ease((lt - o['_t']) / 0.25); w = int(im.shape[1] * e)
            if w > 4: paste(c, im[:, :w], x, y + ri * 105)
            x += im.shape[1] + 16
@lru_cache(64)
def tag_img(text, side):
    col = COL[side]; f = font(54); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); tw = int(d.textlength(text, font=f))
    w, h = tw + 64, 88; im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), fill=(10, 11, 18, 230))
    for (x, dx) in ((0, 1), (w - 1, -1)):
        d.line((x, 0, x + dx * 18, 0), fill=col + (255,), width=5); d.line((x, 0, x, h), fill=col + (255,), width=5); d.line((x, h - 1, x + dx * 18, h - 1), fill=col + (255,), width=5)
    d.text((w / 2, h / 2 + 2), text, font=f, fill=WHITE, anchor='mm'); return np.array(im)

def counter(c, o, lt, y):
    a = o['_t']
    if lt < a: return
    v = o['value'] * ease((lt - a) / o.get('dur', 0.9)); s = f"{v:,.0f}".replace(',', '.')
    im = txt(o.get('prefix', '') + s + o.get('suffix', ''), o.get('size', 180), COL[o.get('side', 'both')], stroke=5, glow=COL[o.get('side', 'both')])
    e = back((lt - a) / 0.35); im2 = scaled(im, max(e, 0.01)); paste(c, im2, W / 2 - im2.shape[1] / 2, y - im2.shape[0] / 2)
    if o.get('label'):
        lb = txt(o['label'], 50, WHITE, stroke=4); paste(c, lb, W / 2 - lb.shape[1] / 2, y + im.shape[0] / 2 - 60, alpha=ease((lt - a - .15) / .3))

def result_banner(c, o, lt):
    a = o['_t']; d = lt - a
    if d < 0 or d > 1.5: return 0
    side = o['side']; col = COL[side]
    inn = 1 - (1 - clamp(d / 0.35)) ** 4; out = clamp((d - 1.15) / 0.35) ** 3; x = int((1 - inn) * -W + out * W)
    y = 1180; h = 200
    ov = np.zeros((h, W, 4), np.uint8); ov[..., :3] = col; ov[..., 3] = 235
    sk = np.zeros((h, W, 4), np.uint8)
    M = np.float32([[1, -0.25, h * 0.25], [0, 1, 0]]); ov = cv2.warpAffine(ov, M, (W, h))
    paste(c, ov, x, y)
    t1 = txt('+1', 150, (12, 12, 16)); t2 = txt(NAME[side], 96, (12, 12, 16))
    paste(c, t1, x + 90, y + h / 2 - t1.shape[0] / 2 + 6); paste(c, t2, x + 120 + t1.shape[1], y + h / 2 - t2.shape[0] / 2 + 4)
    return max(0, 1 - d / 0.25) * 0.7

def scene_round(c, t, lt, L, sc):
    n = sc['round']; topic = sc['topic']
    # big outline ROUND text drifting
    r = txt('ROUND', 260, (90, 96, 120), outline=True); paste(c, r, W / 2 - r.shape[1] / 2 + 60 * math.sin(lt * 0.8) - 40 * lt, 420)
    # 3D flip of the number plate
    p = ease(lt / 0.55); ang = (1 - p) * math.pi / 2 * 0.98
    plate = np.zeros((520, 520, 4), np.uint8); plate[..., :3] = (14, 15, 22); plate[..., 3] = 245
    plate[:10, :, :3] = HUD; plate[-10:, :, :3] = HUD
    num = txt(str(n), 430, WHITE); plate_im = plate.copy()
    paste_np = num[:, :, :]; ph, pw = paste_np.shape[:2]
    oy, ox = (520 - ph) // 2, (520 - pw) // 2
    reg = plate_im[max(oy, 0):max(oy, 0) + min(ph, 520), max(ox, 0):max(ox, 0) + min(pw, 520)]
    s = paste_np[:reg.shape[0], :reg.shape[1]]; al = s[..., 3:4] / 255.0
    reg[..., :3] = (reg[..., :3] * (1 - al) + s[..., :3] * al).astype(np.uint8)
    draw_quad(c, plate_im, (0, 40, 1300), 520, 520, rx=ang, cam=(0, 0, 0))
    lab = txt(f'ĐIỂM {n}/{NROUNDS}', 52, HUD); paste(c, lab, W / 2 - lab.shape[1] / 2, 1240, alpha=ease((lt - .2) / .3))
    tp = txt(topic, 150, WHITE, stroke=5, glow=(120, 140, 200))
    e = ease((lt - 0.3) / 0.4); vis = int(tp.shape[0] * e)
    if vis > 2: paste(c, tp[:vis], W / 2 - tp.shape[1] / 2, 1310 + (1 - e) * 60)
    return max(0, 1 - lt / 0.15)

def scene_ping(c, t, lt, L, sc):
    for k, (side, img, val) in enumerate(sc['items']):
        e = back((lt - k * 0.35) / 0.4)
        if e <= 0.01: continue
        y0 = 330 + k * 430; col = COL[side]
        pnl = np.zeros((380, W - 120, 4), np.uint8); pnl[..., :3] = (12, 13, 20); pnl[..., 3] = 235
        pnl[:, :10, :3] = col; pnl[:, :10, 3] = 255
        crop = Image.open(path(img)).convert('RGB'); crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS); crop.thumbnail((380, 150))
        ca = np.dstack([np.array(crop), np.full((crop.height, crop.width), 255, np.uint8)])
        pnl[120:120 + crop.height, 50:50 + crop.width] = ca
        nm = txt(NAME[side], 56, col); pnl_pil = pnl
        im = scaled(pnl_pil, e); x = 60 + (1 - e) * 200 * (-1 if k == 0 else 1)
        paste(c, im, x, y0)
        if e > 0.9:
            paste(c, nm, 90, y0 + 20)
            v = txt(val, 230, col, glow=col); paste(c, v, W - 80 - v.shape[1], y0 + 190 - v.shape[0] / 2)

_cr = np.random.RandomState(5); CONF = [(_cr.uniform(-1, 1), _cr.uniform(700, 1500), _cr.uniform(14, 30), _cr.uniform(-8, 8), _cr.rand() * 6.28, _cr.randint(0, 3)) for _ in range(140)]
def confetti(c, tau, side):
    if not (0 <= tau < 3.0): return
    cols = [COL[side], WHITE, (255, 240, 170)]; ov = c.copy(); fade = clamp((3.0 - tau) / 0.6)
    for dx, sp, sz, rs, ph, ci in CONF:
        ang = -math.pi / 2 + dx * 0.9; vx = math.cos(ang) * sp; vy = math.sin(ang) * sp
        x = W / 2 + vx * tau; y = 1250 + vy * tau + 0.5 * 1400 * tau * tau
        if not (-40 < x < W + 40 and -40 < y < H + 40): continue
        w = sz * abs(math.cos(ph + rs * tau)); a = ph + rs * tau * 0.5
        R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]], np.float32)
        pts = (np.array([[-w, -sz / 2], [w, -sz / 2], [w, sz / 2], [-w, sz / 2]], np.float32) @ R.T + [x, y]).astype(np.int32)
        cv2.fillConvexPoly(ov, pts, cols[ci], cv2.LINE_AA)
    cv2.addWeighted(ov, fade, c, 1 - fade, 0, c)

# ---------- subtitles ----------
def strip(w): return re.sub(r'[,.?!:;“”"…]', '', w)
@lru_cache(64)
def sub_img(words, k, side):
    hi = COL[side] if side != 'both' else (255, 226, 90)
    for sz in (100, 92, 84, 76, 68):
        f = font(sz); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); sp = d.textlength(' ', font=f)
        tw = sum(d.textlength(w, font=f) for w in words) + sp * (len(words) - 1)
        if tw <= W - 110: break
    im = Image.new('RGBA', (W, 240), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = (W - tw) / 2
    for i, w in enumerate(words):
        fill = hi if i == k else (WHITE if i < k else (190, 194, 206))
        d.text((x, 120), w, font=f, fill=fill, anchor='lm', stroke_width=8, stroke_fill=(0, 0, 0)); x += d.textlength(w, font=f) + sp
    return np.array(im)
def subtitle(c, t, k, side, y=1600):
    s = SENT[k]; ws = s['words']
    for gi, (g0, g1) in enumerate(s['groups']):
        a = ws[g0]['s']; e = ws[g1]['e']; nx = s['groups'][gi + 1] if gi + 1 < len(s['groups']) else None
        e2 = ws[nx[0]]['s'] if nx else min(e + 0.35, B[k + 1])
        if a - 0.05 <= t < e2:
            words = tuple(strip(ws[i]['w']) for i in range(g0, g1 + 1)); kk = sum(1 for i in range(g0, g1 + 1) if t >= ws[i]['s']) - 1
            if t > e: kk = len(words)
            im = sub_img(words, max(kk, 0), side); al = ease((t - a + 0.05) / 0.12)
            paste(c, im, 0, y - 120 + int((1 - al) * 20), alpha=al); return

# ---------- frame ----------
def scene_frame(t, k):
    sc = SC[k]; lt = t - B[k]; L = B[k + 1] - B[k]; f = int(t * FPS); lay = sc['layout']; mode = sc.get('mode', 'both')
    c = background(t, mode); flash = 0.0
    if lay == 'tunnel': scene_tunnel(c, t, lt, L, sc)
    elif lay == 'carousel': scene_carousel(c, t, lt, L, sc)
    elif lay == 'round': flash = scene_round(c, t, lt, L, sc)
    elif lay in ('ping', 'metric'): scene_ping(c, t, lt, L, sc)
    elif lay == 'band':
        bh = sc.get('band_h', BAND_H)
        if 'seq' in sc:
            seq = [(word_time(k, at), im) for im, at in sc['seq']]; cur = [x for x in seq if x[0] <= lt] or [seq[0]]
            if len(cur) > 1 and lt - cur[-1][0] < 0.5: band(c, cur[-2][1], lt, L, sc.get('side', 'a'), h=bh)
            st = cur[-1][0] if len(cur) > 1 else 0.0
            band(c, cur[-1][1], lt, L, sc.get('side', 'a'), h=bh, wipe=st, focus=tuple(sc.get('focus', (0.5, 0.5))))
        else: band(c, sc['img'], lt, L, sc.get('side', 'a'), h=bh, focus=tuple(sc.get('focus', (0.5, 0.5))), zoom=tuple(sc.get('zoom', (1.0, 1.14))))
    elif lay == 'split':
        band(c, sc['a'], lt, L, 'a', y=300, h=500, zoom=(1.0, 1.06)); band(c, sc['b'], lt, L, 'b', y=830, h=500, zoom=(1.0, 1.06), wipe=0.12)
    elif lay == 'final':
        s, _ = score_at(t); big = txt(f"{s['a']}  -  {s['b']}", 330, WHITE, stroke=6)
        e = back(lt / 0.5); im = scaled(big, max(e, .01)); paste(c, im, W / 2 - im.shape[1] / 2, 720 - im.shape[0] / 2)
        for side, x in (('a', W * 0.25), ('b', W * 0.75)):
            nm = txt(NAME[side], 64, COL[side]); paste(c, nm, x - nm.shape[1] / 2, 930, alpha=e)
    ovs = sc.get('overlays', [])
    info_y = sc.get('info_y', (BAND_Y + sc.get('band_h', BAND_H) + 40) if lay == 'band' else (1350 if lay == 'split' else 1200))
    cnts = [o for o in ovs if o['type'] == 'counter']
    for i, o in enumerate(cnts): counter(c, o, lt, (info_y + 110 + i * 230) if len(cnts) > 1 else info_y + 90)
    for o in ovs:
        if o['type'] == 'kinetic': kinetic(c, o, lt, o.get('y', info_y))
    tg = [o for o in ovs if o['type'] == 'tag']
    if tg: tags(c, tg, lt, sc.get('tag_y', info_y + 20))
    if t >= P.get('scoreboard_from', 3.0): scoreboard(c, t, appear=P.get('scoreboard_from', 3.0))
    for o in ovs:
        if o['type'] == 'result': flash = max(flash, result_banner(c, o, lt))
        if o['type'] == 'slam':
            d = lt - o['_t']
            if d >= 0:
                s = 2.3 - 1.3 * ease(d / 0.25); im = txt(o['text'], o.get('size', 190), COL[o.get('side', 'both')], stroke=10, glow=(0, 0, 0))
                im2 = scaled(im, s); paste(c, im2, W / 2 - im2.shape[1] / 2, o.get('y', 860) - im2.shape[0] / 2, alpha=clamp(d * 4))
                flash = max(flash, 1 - d / 0.22)
    for o in ovs:
        if o['type'] == 'boost': confetti(c, lt - o['_t'], o['side'])
    subtitle(c, t, k, sc.get('sub', mode))
    hud(c, t)
    cv2.add(c, NOISE[(int(t * 30)) % 4], dst=c); cv2.subtract(c, scanlines(), dst=c); cv2.subtract(c, vignette(), dst=c)
    if flash > 0:
        fl = flash * flash; dx = int(7 * fl * math.sin(t * 38)); dy = int(5 * fl * math.cos(t * 31))
        if dx or dy: c = np.roll(np.roll(c, dx, 1), dy, 0)
        c = cv2.add(c, np.full_like(c, int(40 * fl)))
    return c

XF = 0.34
def _zoom(img, z, dx=0.0):
    M = np.array([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z)]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
def frame(t, k):
    lt = t - B[k]; fr = scene_frame(t, k)
    if k > 0 and lt < XF:
        u = lt / XF; a = u * u * (3 - 2 * u); g = scene_frame(t, k - 1)
        # push transition: old slides out left with zoom, new slides in from right, directional motion blur
        go = _zoom(g, 1 + 0.08 * a, -W * 0.35 * a); fi = _zoom(fr, 1.08 - 0.08 * a, W * 0.35 * (1 - a))
        mix = cv2.addWeighted(go, 1 - a, fi, a, 0)
        kb = int(70 * math.sin(math.pi * u)) | 1
        if kb > 3: mix = cv2.blur(mix, (kb, 1))
        fr = mix
    if t < 0.2: fr = (fr * (t / 0.2)).astype(np.uint8)
    if DUR - t < 0.7: fr = (fr * max((DUR - t) / 0.7, 0)).astype(np.uint8)
    return fr

def render(k):
    f0 = round(B[k] * FPS); f1 = round(B[k + 1] * FPS)
    tmp = f'{OUT}/s{k:02d}.tmp.mp4'; fin = f'{OUT}/s{k:02d}.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '21', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-f', 'mp4', tmp], stdin=subprocess.PIPE)
    for fn in range(f0, f1): p.stdin.write(np.ascontiguousarray(frame(fn / FPS, k)).tobytes())
    p.stdin.close(); rc = p.wait()
    if rc == 0: os.replace(tmp, fin)
    return k, rc

if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[2] == 'test':
        ks = [int(x) for x in sys.argv[3:]] or list(range(N)); ims = []
        for k in ks:
            t = B[k] + (B[k + 1] - B[k]) * P.get('test_pos', 0.7); Image.fromarray(frame(t, k)).save(f'{OUT}/test_{k:02d}.jpg', quality=88)
            ims.append(Image.open(f'{OUT}/test_{k:02d}.jpg').resize((360, 640)))
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols; s = Image.new('RGB', (360 * cols, 640 * rows))
        for i, im in enumerate(ims): s.paste(im, ((i % cols) * 360, (i // cols) * 640))
        s.save(f'{OUT}/contact.jpg', quality=85); print('contact'); sys.exit()
    with Pool(P.get('workers', 2)) as pool:
        for r in pool.imap_unordered(render, range(N)): print(r, flush=True)
    with open(f'{OUT}/list.txt', 'w') as fh:
        for k in range(N): fh.write(f"file 's{k:02d}.mp4'\n")
    ev = []
    for k in range(N):
        for o in SC[k].get('overlays', []): ev.append([B[k] + o['_t'], {'result': 'stamp', 'slam': 'stamp', 'counter': 'counter', 'boost': 'stamp'}.get(o['type'], 'chip')])
        if SC[k]['layout'] == 'round': ev.append([B[k], 'stamp'])
    json.dump({'B': B, 'DUR': DUR, 'events': ev}, open(f'{OUT}/timeline.json', 'w'))
    print('done', DUR)
