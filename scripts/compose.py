"""Vertical (1080x1920) narrated video: gameplay footage panel + illustration image cards + header + section chips.
usage:
  python3 compose.py project.json              # timeline.json + final video (needs subs + mix.wav for full build)
  python3 compose.py project.json timeline     # only write timeline.json (shot/chip times, used by mix.py)
  python3 compose.py project.json test 3 9 14  # still frames (middle of sentences 3, 9, 14) -> render/contact.jpg
"""
import sys, os, json, math, re, subprocess, unicodedata
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
cv2.setNumThreads(2)

W, H = 1080, 1920
P = json.load(open(sys.argv[1], encoding='utf-8'))
BASE = os.path.dirname(os.path.abspath(sys.argv[1]))
def path(p): return p if os.path.isabs(p) else os.path.join(BASE, p)
OUT = path(P.get('workdir', 'render')); os.makedirs(OUT, exist_ok=True)
FPS = P.get('fps', 30)
FONT = P.get('font', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
ACC = tuple(P.get('accent', [255, 214, 60]))
WHITE = (255, 255, 255)
AL = json.load(open(path(P.get('align', 'align.json')), encoding='utf-8'))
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
    if isinstance(spec, (int, float)): return B[int(spec) + 1] if end else B[int(spec)]
    k, key = spec; ws = [norm(w['w']) for w in SENT[k]['words']]; kk = [norm(x) for x in key.split()]
    for i in range(len(ws) - len(kk) + 1):
        if ws[i:i + len(kk)] == kk: return max(SENT[k]['words'][i]['s'] - 0.12, B[k])
    print('WARN keyword not found', k, key); return B[k]

SHOTS = []
for s in P.get('shots', []):
    a = tspec(s['start']); st = s['start']
    e = tspec(s['end'], end=True) if 'end' in s else (B[st + 1] if isinstance(st, int) else B[st[0] + 1])
    SHOTS.append(dict(s, a=a, e=e))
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
def text_rgba(text, size, fill, stroke=7, pad=30):
    f = font(size); d = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    return np.array(im)

@lru_cache(1)
def header():
    parts = P.get('title', '')
    if isinstance(parts, str): parts = [[parts, 'w']]
    for sz in (96, 88, 80, 72, 64, 56):
        f = font(sz); d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        tw = sum(d.textlength(t, font=f) for t, _ in parts)
        if tw <= W - 80: break
    im = Image.new('RGBA', (W, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = (W - tw) / 2
    for t, col in parts:
        col = ACC if col == 'a' else (WHITE if col == 'w' else tuple(col))
        d.text((x, 100), t, font=f, fill=col, anchor='lm', stroke_width=7, stroke_fill=(0, 0, 0)); x += d.textlength(t, font=f)
    return np.array(im)

@lru_cache(32)
def chip_img(text):
    f = font(54); d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); tw = d.textlength(text, font=f)
    bw, bh, pd = int(tw + 70), 92, 30
    g = Image.new('RGBA', (bw + 2 * pd, bh + 2 * pd), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle((pd, pd, pd + bw, pd + bh), radius=20, fill=ACC + (160,)); g = g.filter(ImageFilter.GaussianBlur(14))
    im = Image.new('RGBA', g.size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((pd, pd, pd + bw, pd + bh), radius=20, fill=ACC + (255,))
    d.text((pd + bw / 2, pd + bh / 2 + 2), text, font=f, fill=(18, 18, 24), anchor='mm')
    return np.array(Image.alpha_composite(g, im))

@lru_cache(16)
def card(img, focus=(0.5, 0.5), crop=None):
    im = Image.open(path(img)).convert('RGB')
    if crop: im = im.crop(tuple(crop))           # [x0, y0, x1, y1] e.g. to cut a corner logo
    bw = 8; mw, mh = CARD_W - 2 * bw, CARD_H - 2 * bw
    s = min(mw / im.width, mh / im.height, 2.2)  # never upscale more than 2.2x
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    cw, ch = im.width + 2 * bw, im.height + 2 * bw; pd = 40
    out = Image.new('RGBA', (cw + 2 * pd, ch + 2 * pd), (0, 0, 0, 0))
    sh = Image.new('L', out.size, 0); ImageDraw.Draw(sh).rounded_rectangle((pd + 6, pd + 22, pd + cw + 6, pd + ch + 22), radius=30, fill=170)
    out.putalpha(sh.filter(ImageFilter.GaussianBlur(18)))
    m = Image.new('L', (cw, ch), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=28, fill=255)
    fr = Image.new('RGBA', (cw, ch), WHITE + (255,))
    mi = Image.new('L', im.size, 0); ImageDraw.Draw(mi).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=22, fill=255)
    fr.paste(im, (bw, bw), mi); out.paste(fr, (pd, pd), m)
    return np.array(out)

# ---------- footage ----------
PW, PH = W, int(round(W * 9 / 16 / 2)) * 2      # 1080x608 panel
class Footage:
    """Sequential footage frames. Each time the clip runs out it restarts with the next variant
    (zoomed-in crop, different start point) so a repeat does not look like a copy."""
    VARIANTS = [dict(zoom=1.0, start=0.0), dict(zoom=1.18, start=0.5), dict(zoom=1.1, start=0.25), dict(zoom=1.25, start=0.75)]
    def __init__(self):
        self.p = 0; self.proc = None; self.fb = PW * PH * 3; self.last = np.zeros((PH, PW, 3), np.uint8); self.open()
    def open(self):
        v = (P.get('loop_variants') or self.VARIANTS)[self.p % len(P.get('loop_variants') or self.VARIANTS)]
        ss = P.get('video_offset', 0) if self.p == 0 else v.get('start', 0) * video_dur()
        z = v.get('zoom', 1.0)
        vf = f"fps={FPS}," + (f"crop=iw/{z}:ih/{z}," if z > 1 else '') + \
             f"scale={PW}:{PH}:force_original_aspect_ratio=decrease,pad={PW}:{PH}:(ow-iw)/2:(oh-ih)/2"
        cmd = ['ffmpeg', '-v', 'error', '-ss', str(ss), '-i', path(P['video']), '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        if self.proc: self.proc.kill()
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=self.fb * 4)
    def next(self):
        buf = self.proc.stdout.read(self.fb)
        if len(buf) < self.fb:
            self.p += 1; self.open(); buf = self.proc.stdout.read(self.fb)
            if self.p == 1: print('footage ran out -> repeating with variant', flush=True)
        if len(buf) == self.fb: self.last = np.frombuffer(buf, np.uint8).reshape(PH, PW, 3)
        return self.last
    def close(self):
        if self.proc: self.proc.kill()
@lru_cache(1)
def video_dur():
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path(P['video'])], capture_output=True, text=True)
    return float(r.stdout.strip() or 1e9)
def footage_at(t):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(t % video_dur()), '-i', path(P['video']), '-frames:v', '1',
           '-vf', f"scale={PW}:{PH}:force_original_aspect_ratio=decrease,pad={PW}:{PH}:(ow-iw)/2:(oh-ih)/2", '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.uint8).reshape(PH, PW, 3)

@lru_cache(1)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = ((xx - W / 2) / (W / 2)) ** 2 * 0.5 + ((yy - H / 2) / (H / 2)) ** 2 * 0.9
    return np.repeat((np.clip(r - 0.2, 0, 1) ** 1.3 * 110).astype(np.uint8)[..., None], 3, 2)

def compose(t, fr):
    # blurred, darkened background from the footage itself
    cw = int(PH * 9 / 16); x0 = (PW - cw) // 2
    bg = cv2.resize(fr[:, x0:x0 + cw], (90, 160), interpolation=cv2.INTER_AREA)
    bg = cv2.GaussianBlur(bg, (0, 0), 6); c = cv2.resize(bg, (W, H), interpolation=cv2.INTER_LINEAR)
    c = (c.astype(np.float32) * 0.55).astype(np.uint8); cv2.subtract(c, vignette(), dst=c)
    shot = next((s for s in SHOTS if s['a'] <= t < s['e']), None)
    py = PANEL_CY - PH // 2
    if shot is None:
        c[py:py + PH] = fr; cv2.rectangle(c, (0, py - 3), (W, py - 1), ACC, -1); cv2.rectangle(c, (0, py + PH), (W, py + PH + 2), ACC, -1)
    else:
        lt, L = t - shot['a'], shot['e'] - shot['a']
        cd = card(shot['img'], tuple(shot.get('focus', (0.5, 0.5))), tuple(shot['crop']) if shot.get('crop') else None)
        # pop-in only; after 0.38 s the card stays perfectly still (no slow zoom -> no 1px jitter)
        s = 0.82 + 0.18 * back(lt / 0.38) if lt < 0.38 else 1.0
        al = min(1.0, lt / 0.15) * min(1.0, max(L - lt, 0) / 0.15)
        im = cv2.resize(cd, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR) if abs(s - 1) > 0.004 else cd
        paste(c, im, W // 2 - im.shape[1] // 2, PANEL_CY - im.shape[0] // 2, al)
    paste(c, header(), 0, TITLE_Y - 100)
    ch = next((x for x in reversed(CHIPS) if x['a'] <= t), None)
    if ch and ch.get('text'):
        im = chip_img(ch['text']); s = max(back((t - ch['a']) / 0.35), 0.01)
        im2 = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR) if s < 0.995 else im
        paste(c, im2, W // 2 - im2.shape[1] // 2, CHIP_Y - im2.shape[0] // 2)
    c[H - 14:H - 4, :int(W * min(t / DUR, 1))] = ACC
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
        ks = [int(x) for x in sys.argv[3:]] or list(range(N)); ims = []
        for k in ks:
            t = (SENT[k]['start'] + SENT[k]['end']) / 2
            ims.append(Image.fromarray(compose(t, footage_at(t + P.get('video_offset', 0)))).resize((360, 640)))
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols; S = Image.new('RGB', (360 * cols, 640 * rows))
        for i, im in enumerate(ims): S.paste(im, ((i % cols) * 360, (i // cols) * 640))
        S.save(f'{OUT}/contact.jpg', quality=85); print('contact', f'{OUT}/contact.jpg'); sys.exit()
    ft = Footage(); n = int(round(DUR * FPS))
    pause = P.get('pause_footage_on_shots', True)   # footage only advances while it is on screen
    subs = path(P.get('subs', 'subs.ass')); fontsdir = os.path.dirname(FONT)
    vf = f"ass={subs}:fontsdir={fontsdir}" if os.path.exists(subs) else 'null'
    mix = path(P.get('mix', f'{OUT}/mix.wav'))
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
    if os.path.exists(mix): cmd += ['-i', mix]
    cmd += ['-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p']
    if os.path.exists(mix): cmd += ['-c:a', 'aac', '-b:a', '192k', '-shortest']
    cmd += ['-movflags', '+faststart', path(P.get('output', 'output.mp4'))]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE); fr = ft.next()
    for i in range(n):
        t = i / FPS; covered = any(s_['a'] + 0.4 <= t < s_['e'] - 0.15 for s_ in SHOTS)
        if not (pause and covered) and i: fr = ft.next()
        enc.stdin.write(np.ascontiguousarray(compose(t, fr)).tobytes())
        if i % (FPS * 10) == 0: print(f'{t:.0f}s / {DUR:.0f}s', flush=True)
    enc.stdin.close(); enc.wait(); ft.close(); print('done ->', P.get('output', 'output.mp4'))
