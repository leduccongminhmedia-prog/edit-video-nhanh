#!/usr/bin/env python3
"""Kiểm tra trước khi dựng: công cụ, thư viện, font, video nền, và (nếu truyền thư mục dự án) file của dự án.
usage: python3 kiem_tra.py [thu_muc_du_an]      thoát mã 1 nếu có lỗi nặng"""
import os, sys, json, shutil, subprocess, importlib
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
        try: P = json.load(open(pj, encoding='utf-8'))
        except Exception as e: bad(f'project.json loi cu phap: {e}'); P = None
        if P:
            p = lambda x: x if os.path.isabs(x) else os.path.join(D, x)
            v = P.get('video', 'random')
            if v != 'random' and v: (ok if os.path.isfile(p(v)) else warn)(f'video nen: {v}' if os.path.isfile(p(v)) else f'video nen khong ton tai: {v} (se chon ngau nhien)')
            miss = sorted({s['img'] for s in P.get('shots', []) if not os.path.isfile(p(s['img']))})
            (bad if miss else ok)(('thieu anh: ' + ', '.join(miss)) if miss else f"{len(P.get('shots', []))} anh trong shots deu co")
            if P.get('fit') not in (None, 'contain', 'cover'): warn('"fit" chi nhan contain hoac cover')
            if not os.path.isfile(os.path.join(D, 'script.txt')): bad('thieu script.txt')
            else:
                n = len([l for l in open(os.path.join(D, 'script.txt'), encoding='utf-8') if l.strip()])
                def mx(x):
                    if isinstance(x, dict): return -1
                    return x if isinstance(x, int) else (x[0] if isinstance(x, list) else -1)
                hi = max([mx(s.get('start', -1)) for s in P.get('shots', [])] + [mx(s.get('end', -1)) for s in P.get('shots', [])] + [mx(c.get('at', -1)) for c in P.get('chips', [])] + [-1])
                (warn if hi >= n else ok)(f'cau so {hi} vuot so cau ({n}) trong script.txt' if hi >= n else f'script co {n} cau, moc cao nhat la cau {hi}')
print()
print('KET QUA:', 'CO LOI, sua roi chay lai' if ERR else ('OK' + (f' ({len(WARN)} canh bao)' if WARN else '')))
sys.exit(1 if ERR else 0)
