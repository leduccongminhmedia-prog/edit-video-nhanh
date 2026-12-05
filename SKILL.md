---
name: video-so-sanh-doc
description: Quy trình dựng video Shorts dọc 1080x1920 so sánh hai đối tượng (A vs B) từ ảnh, video quay màn hình, giọng đọc và nhạc nền, với 2 phong cách dựng: thẻ 3D (cards) và trận đấu có bảng tỉ số (arena).
---

# Video so sánh dọc (A vs B)

Dùng khi cần dựng một video dọc 1080×1920 so sánh hai đối tượng (hai phiên bản game, hai sản phẩm, xưa và nay…). Đầu vào gồm ảnh chụp màn hình, video quay màn hình, file giọng đọc và nhạc nền.

## Hai phong cách
- **cards** (`scripts/render.py`):
  - Thẻ ảnh 3D nghiêng có quầng sáng và phản chiếu.
  - Bố cục chia đôi trên/dưới có đồng xu VS.
  - Các hiệu ứng: chip từ khóa, số liệu chạy, chữ lớn đập xuống, bảng chỉ số đôi, dải thời gian.
- **arena** (`scripts/arena.py`): cả video là một trận đấu nhiều round.
  - Bảng tỉ số lật số kiểu bảng điện.
  - Mỗi điểm so sánh mở đầu bằng thẻ ROUND có số lật 3D.
  - Dải "+1" quét ngang khi một bên ăn điểm.
  - Đường hầm 3D camera bay xuyên qua ảnh cho mở đầu và kết thúc. Vòng ảnh 3D xoay khi liệt kê.
  - Khung HUD. Chuyển cảnh trượt có nhòe chuyển động.
  - Có thể đẩy điểm một bên lên rất cao (ví dụ 99) kèm pháo giấy.
  - Nên dựng ở 60fps.

## Quy trình

1. **Lời thoại**
   - Nếu phải tự viết: tra nguồn trước, chỉ dùng số liệu có nguồn.
   - Câu đầu là hook khoảng 3 giây.
   - Viết số bằng chữ để giọng AI đọc chuẩn.
   - Ước lượng khoảng 4 từ mỗi giây khi giọng đã tăng tốc 1.15.
   - Với kiểu arena, mỗi điểm so sánh mở đầu bằng một câu ngắn riêng ("Điểm thứ …, <chủ đề>.") để làm thẻ ROUND.
   - File `script.txt` ghi mỗi câu một dòng.

2. **Tư liệu**
   - Ảnh để trong `assets/`. Làm contact sheet để phân loại ảnh bên A và bên B, ghép cặp cùng loại màn hình.
   - Cắt khung hình video bằng `scripts/extract_frames.sh video.mp4 frames_a 60`. Video quay trên iPhone có metadata xoay và ffmpeg tự xoay đúng, không thêm transpose.
   - Thiếu ảnh thì cắt thêm từ video.
   - Muốn so sánh một chỉ số hiện trên màn hình thì cắt vùng đó thành `assets/metric_a.png` và `assets/metric_b.png`.

3. **Căn giọng**
   - Tăng tốc giọng bằng `atempo` (giữ cao độ), mặc định 1.15.
   - `scripts/align.py voice.wav script.txt align.json` căn từng câu theo khoảng lặng, không cần nhận dạng giọng nói. Điểm cắt câu phải rơi vào các khoảng nghỉ dài.

4. **project.json** (khung mẫu trong `templates/cards` và `templates/arena`)
   - `sides`: a và b, mỗi bên có `name` và `color`.
   - `scenes`: **đúng một cảnh cho mỗi câu** trong script.txt.
   - `overlays[].at`: từ khóa có trong câu (overlay hiện đúng lúc đọc tới) hoặc số giây tính từ đầu cảnh.
   - Kiểu cards:
     - `title` là danh sách [chữ, a|b|w].
     - layout: `hook`, `split`, `single`, `tall`.
     - overlay: `chip`, `counter`, `stamp`, `metric`, `timeline`.
   - Kiểu arena:
     - `rounds` là số round, `fps` nên để 60.
     - layout: `tunnel` (imgs: [[ảnh, side]]), `split`, `band` (img hoặc `seq` [[ảnh, từ khóa]], `band_h`), `round` (`round`, `topic`), `carousel`, `metric` (`items`), `final`.
     - overlay: `result` (+1 cho side), `boost` (`to`, `dur`), `slam`, `kinetic`, `tag`, `counter`.
   - Video trong thẻ: `{"frames": "frames_a", "offset": giây}`.
   - Font Anton có tiếng Việt nhưng thiếu một số ký hiệu (▸, ✓), nên dùng dấu hai chấm.

5. **Xem thử**: `python3 scripts/arena.py project.json test 0 3 7` (hoặc `render.py`) tạo `render/contact.jpg`. Kiểm tra chữ có đè lên ảnh không và có ô vuông lỗi font không.

6. **Dựng**: `scripts/build.sh <thư mục> giong.mp3 1.15 nhac.mp3 arena|cards`. Lệnh này tăng tốc giọng, căn câu, render song song từng cảnh, trộn nhạc có ducking cùng SFX tổng hợp (vút và thud khi chuyển cảnh, pop, boom), rồi ghép file.

7. **Bàn giao**: gửi video kèm vài dòng tóm tắt: thời lượng, các cảnh chính, những phần nào là ước lượng (thời điểm từ khóa được căn theo khoảng lặng).

## Quy tắc phong cách mặc định
- Phụ đề **một dòng, tối đa 5 từ**, bỏ dấu câu, giữ dấu thanh, nằm **dưới ảnh** (không đè lên ảnh), căn giữa, tô sáng từng từ.
- Nhãn trên thẻ nhỏ, đặt ở góc.
- Không dùng hạt bụi hay sóng nhạc phản ứng theo giọng.
- Giọng ×1.15. Nhạc nền nhỏ dưới giọng, tự giảm khi có lời.
- Hook 3 giây đầu phải có chuyển động mạnh.
- Ảnh có watermark thì xoá bằng `cv2.inpaint` với mặt nạ lấy từ các điểm ảnh trắng chung giữa các ảnh.

## Yêu cầu
Python 3 với numpy, opencv-python, Pillow (`requirements.txt`); ffmpeg; font Anton (đường dẫn mặc định `/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf`, đổi bằng khóa `font`).
