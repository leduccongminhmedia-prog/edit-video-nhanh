#!/usr/bin/env python3
"""Chọn ngẫu nhiên video nền cho dự án.

usage: chon_video_nen.py <project.json> [--doi]

- Nếu khóa "video" trong project.json là "random", để trống, hoặc trỏ tới file không tồn tại,
  script chọn ngẫu nhiên một video trong assets/video_nen/ của skill và ghi đường dẫn vào project.json.
- Nếu "video" đã trỏ tới một file có thật (ví dụ video người dùng vừa gửi) thì giữ nguyên.
- --doi: bắt buộc chọn lại một video ngẫu nhiên khác video hiện tại.
"""
import json, os, random, sys

pj = sys.argv[1]
force = '--doi' in sys.argv[2:]
here = os.path.dirname(os.path.abspath(__file__))
pool_dir = os.path.join(here, '..', 'assets', 'video_nen')
if not os.path.isdir(pool_dir): sys.exit(f'chon_video_nen.py: khong thay thu muc {pool_dir}')
pool = sorted(os.path.abspath(os.path.join(pool_dir, f)) for f in os.listdir(pool_dir)
              if f.lower().endswith(('.mp4', '.mov', '.mkv', '.webm')))
P = json.load(open(pj, encoding='utf-8-sig'))
base = os.path.dirname(os.path.abspath(pj))
cur = P.get('video') or ''
cur_path = cur if os.path.isabs(cur) else os.path.join(base, cur)
if cur and cur != 'random' and os.path.exists(cur_path) and not force:
    print('giu video nen:', cur)
    sys.exit(0)
if not pool:
    sys.exit('assets/video_nen/ khong co video nao')
choices = [p for p in pool if os.path.abspath(p) != os.path.abspath(cur_path)] or pool
P['video'] = random.choice(choices)
P.pop('video_offset', None)
json.dump(P, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('video nen ngau nhien:', os.path.basename(P['video']))
