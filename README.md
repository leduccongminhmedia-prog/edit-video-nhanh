# video-so-sanh-doc

Quy trình dựng video Shorts dọc 1080×1920 so sánh hai đối tượng (A vs B) từ ảnh chụp màn hình, video quay màn hình, giọng đọc và nhạc nền. Dựng hoàn toàn bằng Python + ffmpeg.

Thư mục này đồng thời là một **Claude skill**: `SKILL.md` là hướng dẫn cho Claude.

## Hai phong cách

| Phong cách | Script | Đặc điểm |
|---|---|---|
| cards | `scripts/render.py` | Thẻ ảnh 3D nghiêng, chia đôi có VS, chip từ khóa, số liệu chạy, chữ đập xuống |
| arena | `scripts/arena.py` | Trận đấu nhiều round: bảng tỉ số lật số, thẻ ROUND lật 3D, đường hầm 3D, vòng ảnh xoay, khung HUD, 60fps |

## Cài đặt

```bash
pip install -r requirements.txt
# cần ffmpeg và font Anton (Google Fonts)
```

## Cách dùng

```bash
# 1. tạo thư mục dự án từ khung mẫu
cp -r templates/arena myproj      # hoặc templates/cards
# đặt ảnh vào myproj/assets/, sửa myproj/script.txt (mỗi câu một dòng)
# và myproj/project.json (đúng một cảnh cho mỗi câu)

# 2. cắt khung hình từ video quay màn hình (nếu dùng)
scripts/extract_frames.sh video_a.mp4 myproj/frames_a 60
scripts/extract_frames.sh video_b.mp4 myproj/frames_b 60

# 3. xem thử vài khung hình (cần align.json: chạy build.sh một lần hoặc align.py trước)
python3 scripts/align.py myproj/voice.wav myproj/script.txt myproj/align.json
python3 scripts/arena.py myproj/project.json test 0 3 7

# 4. dựng toàn bộ: giọng, tốc độ, nhạc, phong cách
scripts/build.sh myproj giong.mp3 1.15 nhac.mp3 arena
```

## Cấu trúc

```
SKILL.md                  hướng dẫn cho Claude
scripts/align.py          căn từng câu lời thoại theo khoảng lặng của giọng đọc
scripts/render.py         phong cách cards
scripts/arena.py          phong cách arena
scripts/mix.py            trộn giọng, nhạc nền (ducking) và hiệu ứng âm thanh
scripts/build.sh          chạy cả quy trình
scripts/extract_frames.sh cắt khung hình từ video
templates/cards/          project.json và script.txt khung
templates/arena/          project.json và script.txt khung
```
