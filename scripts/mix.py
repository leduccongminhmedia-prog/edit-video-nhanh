"""Mix narration + ducked background music + small SFX (whoosh on each image shot, hit on each section chip).
usage: python3 mix.py project.json   (needs render/timeline.json from compose.py ... timeline)"""
import sys, os, json, subprocess, wave, numpy as np
P = json.load(open(sys.argv[1], encoding='utf-8-sig')); BASE = os.path.dirname(os.path.abspath(sys.argv[1]))
path = lambda p: p if os.path.isabs(p) else os.path.join(BASE, p)
OUT = path(P.get('workdir', 'render')); TL = json.load(open(OUT + '/timeline.json')); SR = 44100
def load(p, ch):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path(p), '-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True)
    if r.returncode or not r.stdout: sys.exit(f'mix.py: ffmpeg khong doc duoc {p}: {r.stderr.decode(errors="ignore")[:200]}')
    return np.frombuffer(r.stdout, np.float32).reshape(-1, ch).copy()
D = TL['DUR']; n = int(D * SR) + SR
v = load(P.get('voice', 'voice.wav'), 1)[:, 0]; V = np.zeros(n, np.float32); V[:min(len(v), n)] = v[:n]
M = np.zeros((n, 2), np.float32)
if P.get('music') and os.path.exists(path(P['music'])):
    m = load(P['music'], 2)
    while len(m) < n: m = np.concatenate([m, m])        # loop short music
    M[:] = m[:n]
else: print('WARN mix.py: khong co nhac nen (khong truyen tham so nhac cho build.sh?) -> video chi co giong doc', file=sys.stderr)
rng = np.random.RandomState(3); S = np.zeros(n, np.float32)
def add(t, y, g):
    i = int(max(t, 0) * SR); y = y[:max(0, n - i)]; S[i:i + len(y)] += y * g
def whoosh():
    L = int(0.4 * SR); x = rng.randn(L).astype(np.float32); y = np.zeros(L, np.float32); s = 0.0
    for i in range(L):
        a = 0.02 + 0.45 * np.sin(np.pi * i / L) ** 1.5; s += a * (x[i] - s); y[i] = s
    y *= np.sin(np.pi * np.linspace(0, 1, L)) ** 2; return y / (np.abs(y).max() + 1e-6)
def tone(f0, f1, dec, L):
    tt = np.arange(int(L * SR)) / SR; f = f1 + (f0 - f1) * np.exp(-tt * dec)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * dec * 0.6)).astype(np.float32)
W1 = whoosh(); BOOM = tone(140, 42, 14, 0.55)
HIT = BOOM + 0.4 * (rng.randn(len(BOOM)) * np.exp(-np.arange(len(BOOM)) / SR * 30)).astype(np.float32)
for t, typ in TL['events']:
    if typ == 'shot': add(t - 0.12, W1, 0.30)
    elif typ == 'chip': add(t, HIT, 0.45)
add(0.0, HIT, 0.5)
k = int(0.08 * SR)   # 80 ms moving average of |voice| via cumulative sum (np.convolve was O(n*k) and very slow on long audio)
cs = np.concatenate([[0], np.cumsum(np.abs(V), dtype=np.float64)]); ii = np.arange(n)
env = np.clip((cs[np.clip(ii - k // 2 + k, 0, n)] - cs[np.clip(ii - k // 2, 0, n)]) / k * 8, 0, 1).astype(np.float32)
sm = np.zeros_like(env); a = 0.0
for i in range(0, n, 256):
    tgt = env[i]; a = a + (tgt - a) * (0.5 if tgt > a else 0.02); sm[i:i + 256] = a
mg = P.get('music_gain', 0.2) * (1 - 0.6 * sm)
fade = np.ones(n, np.float32); fi = int(0.4 * SR); fo = int(1.8 * SR); end = int(D * SR)
fade[:fi] = np.linspace(0, 1, fi); fo = min(fo, end); fade[end - fo:end] = np.linspace(1, 0, fo); fade[end:] = 0
mix = M * (mg * fade)[:, None] + (V + S * 0.8 * (1 - 0.4 * sm))[:, None]
mix = np.tanh(mix * 1.1) / np.tanh(1.1)
pcm = (np.clip(mix[:end], -1, 1) * 32767).astype(np.int16)
with wave.open(OUT + '/mix.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('mix ok', round(D, 2))
