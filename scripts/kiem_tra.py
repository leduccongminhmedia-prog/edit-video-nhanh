#!/usr/bin/env python3
"""Kiểm tra trước khi dựng: công cụ, thư viện, font, video nền, và (nếu truyền thư mục dự án) file của dự án.
usage: python3 kiem_tra.py [thu_muc_du_an]      thoát mã 1 nếu có lỗi nặng"""
import hashlib, os, sys, json, shutil, subprocess, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); ERR = []; WARN = []
def ok(m): print('  OK  ', m)
def bad(m): print('  LOI ', m); ERR.append(m)
def warn(m): print('  CANH', m); WARN.append(m)
print('Cong cu')
for t in ('ffmpeg', 'ffprobe'):
    (ok if shutil.which(t) else bad)(f'{t}' if shutil.which(t) else f'chua cai {t}')
if shutil.which('ffmpeg'):
    f = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True).stdout
    e = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout
    (ok if ' ass ' in f else bad)("bo loc 'ass' (libass)" if ' ass ' in f else "ffmpeg thieu bo loc 'ass' (can ban build co libass)")
    (ok if 'libx264' in e else bad)('libx264' if 'libx264' in e else 'ffmpeg thieu libx264')
print('Thu vien Python')
for m in ('numpy', 'cv2', 'PIL'):
    try: importlib.import_module(m); ok(m)
    except Exception: bad(f'thieu {m} (pip install -r requirements.txt)')
print('Font')
try:
    sys.path.insert(0, HERE); from fontpath import find_font; ok(find_font())
except SystemExit as e: bad(str(e))
print('Video nen')
pool = os.path.join(HERE, '..', 'assets', 'video_nen')
vids = [f for f in os.listdir(pool) if f.lower().endswith(('.mp4', '.mov', '.mkv', '.webm'))] if os.path.isdir(pool) else []
(ok if vids else warn)(f'{len(vids)} video trong assets/video_nen' if vids else 'assets/video_nen trong (can video nen neu dung "random")')
if len(sys.argv) > 1:
    D = sys.argv[1]; print('Du an', D)
    pj = os.path.join(D, 'project.json')
    if not os.path.isfile(pj): bad('khong co project.json')
    else:
        try:
            with open(pj, encoding='utf-8-sig') as fp: P = json.load(fp)
        except Exception as e: bad(f'project.json loi cu phap: {e}'); P = None
        if P:
            p = lambda x: x if os.path.isabs(x) else os.path.join(D, x)
            v = P.get('video', 'random')
            if v != 'random' and v: (ok if os.path.isfile(p(v)) else warn)(f'video nen: {v}' if os.path.isfile(p(v)) else f'video nen khong ton tai: {v} (se chon ngau nhien)')
            shots = P.get('shots', [])
            for i_, s_ in enumerate(shots):
                if 'img' not in s_ or 'start' not in s_: bad(f'shot so {i_} thieu khoa "img" hoac "start": {s_}')
            shots = [s_ for s_ in shots if 'img' in s_ and 'start' in s_]
            miss = sorted({s['img'] for s in shots if not os.path.isfile(p(s['img']))})
            if miss: bad('thieu anh: ' + ', '.join(miss))
            else:
                ok(f"{len(shots)} anh trong shots deu co")
                from PIL import Image
                seen_path = {}; seen_hash = {}
                for idx, s in enumerate(shots):
                    ap = os.path.abspath(p(s['img']))
                    if ap in seen_path: warn(f"trung duong dan anh giua shot {seen_path[ap]} va {idx}: {s['img']}")
                    else: seen_path[ap] = idx
                    try:
                        with Image.open(ap) as im: iw_, ih_ = im.size; im.verify()
                        if s.get('crop'):
                            x0_, y0_, x1_, y1_ = [int(v) for v in s['crop']]
                            if x0_ < 0 or y0_ < 0 or x1_ > iw_ or y1_ > ih_ or x1_ <= x0_ or y1_ <= y0_:
                                warn(f"crop {s['crop']} cua shot {idx} vuot anh {s['img']} ({iw_}x{ih_}) -> se tu cat lai cho vua")
                        h = hashlib.md5(open(ap, 'rb').read()).hexdigest()
                        if h in seen_hash and seen_hash[h][1] != ap:
                            warn(f"trung noi dung anh (giong MD5) giua shot {seen_hash[h][0]} va {idx}: {s['img']}")
                        elif h not in seen_hash:
                            seen_hash[h] = (idx, ap)
                    except Exception as e:
                        bad(f"anh loi khong doc duoc ({s['img']}): {e}")
                # trung theo noi dung nhin thay (dHash): bat ca anh giong het nhung khac byte (luu lai, nen lai, khac nguon)
                def dhash(ap):
                    with Image.open(ap) as im:
                        g = im.convert('L').resize((17, 16), Image.BILINEAR)
                    px = g.tobytes(); return [px[r * 17 + c] < px[r * 17 + c + 1] for r in range(16) for c in range(16)]
                hs = []
                for idx, s in enumerate(shots):
                    try: hs.append((idx, s['img'], dhash(p(s['img']))))
                    except Exception: pass
                for i_ in range(len(hs)):
                    for j_ in range(i_ + 1, len(hs)):
                        if hs[i_][1] == hs[j_][1]: continue
                        d_ = sum(a != b for a, b in zip(hs[i_][2], hs[j_][2]))
                        if d_ <= 20: warn(f"anh gan nhu giong het (dHash {d_}/256) giua shot {hs[i_][0]} va {hs[j_][0]}: {hs[i_][1]} ~ {hs[j_][1]}")
                        elif d_ <= 40: warn(f"anh rat giong nhau, co the trung goc chup (dHash {d_}/256) giua shot {hs[i_][0]} va {hs[j_][0]}: {hs[i_][1]} ~ {hs[j_][1]}")
            if P.get('fit') not in (None, 'contain', 'cover'): warn('"fit" chi nhan contain hoac cover')
            sp = os.path.join(D, 'script.txt')
            if not os.path.isfile(sp): bad('thieu script.txt')
            else:
                with open(sp, encoding='utf-8-sig') as sf:
                    n = len([l for l in sf if l.strip()])
                def mx(x):
                    if isinstance(x, dict): return -1
                    return int(x) if isinstance(x, (int, float)) else (int(x[0]) if isinstance(x, list) and x else -1)
                hi = max([mx(s.get('start', -1)) for s in shots] + [mx(s.get('end', -1)) for s in shots] + [mx(c.get('at', -1)) for c in P.get('chips', [])] + [-1])
                (warn if hi >= n else ok)(f'cau so {hi} vuot so cau ({n}) trong script.txt' if hi >= n else f'script co {n} cau, moc cao nhat la cau {hi}')
print()
print('KET QUA:', 'CO LOI, sua roi chay lai' if ERR else ('OK' + (f' ({len(WARN)} canh bao)' if WARN else '')))
sys.exit(1 if ERR else 0)
