# video-ke-chuyen-gameplay chủ yếu cfm

Dựng video Shorts dọc 1080×1920 kể chuyện/phân tích nền video gameplay: giọng đọc, ảnh minh họa bật lên đúng câu, tiêu đề cố định, thẻ chương mục, phụ đề tô sáng từng từ, nhạc nền tự giảm khi có lời. Dựng bằng Python + ffmpeg. Thư mục này cũng là một Claude skill (`SKILL.md`).

```bash
pip install numpy opencv-python Pillow     # cần ffmpeg có libass và font Anton
cp -r templates myproj                      # sửa myproj/script.txt và myproj/project.json, ảnh để trong myproj/assets/
bash scripts/build.sh myproj giong.mp3 1.1 nhac.mp3
python3 scripts/compose.py myproj/project.json test 0 3 6   # xem thử (sau khi đã căn câu)
```

| File | Việc |
|---|---|
| scripts/align.py | căn từng câu theo khoảng lặng của giọng đọc |
| scripts/subs.py | phụ đề ASS một dòng, tô sáng từng từ |
| scripts/compose.py | dựng khung hình: nền mờ, video gameplay, thẻ ảnh, tiêu đề, thẻ chương, rồi mã hóa kèm phụ đề và âm thanh |
| scripts/mix.py | trộn giọng, nhạc nền có ducking, tiếng vút/đập |
| scripts/build.sh | chạy cả quy trình, in ước tính và thời gian dựng |
| scripts/kiem_tra.py | kiểm tra ffmpeg, thư viện, font, ảnh, video nền trước khi dựng (`python3 scripts/kiem_tra.py myproj`) |

## Ghi chú phiên bản sửa lỗi
- `align.py`: kịch bản 1 câu không còn ra thời lượng 0; khi giọng đọc có ít khoảng lặng hơn số câu thì chia theo số âm tiết và in cảnh báo (trước đây mọi câu bị dồn về cùng một mốc mà không báo). Quy hoạch động dùng tổng cộng dồn nên nhanh hơn.
- `mix.py`: tính envelope giọng bằng tổng cộng dồn thay cho `np.convolve` (nhanh hơn ~4 lần trên âm thanh 5 phút, kết quả giống hệt); báo lỗi rõ khi ffmpeg không đọc được file.
- `compose.py`: mốc `{"t": giây}` không cần `end`; chỉ số câu vượt phạm vi được kẹp lại; escape đường dẫn phụ đề (dấu `:`, `'`, khoảng trắng); làm tối nền bằng `convertScaleAbs`; bỏ code thừa.
- `subs.py`: loại ký tự `{ } \\` khỏi lời thoại để không phá thẻ ASS.
- `build.sh`: kiểm tra đầu vào, ffmpeg có `ass`, thư viện Python; bỏ `python3 -I` (nó ẩn gói cài bằng `pip --user`).
- Font Anton (OFL) kèm sẵn ở `assets/fonts/`; `fontpath.py` tự tìm font nên chạy được trên máy không cài Anton.

- Đọc `project.json`, `script.txt` được cả khi Notepad lưu kiểu "UTF-8 có BOM" (trước đây báo lỗi cú pháp JSON, còn phụ đề dính ký tự lạ ở từ đầu).
- `build.sh` đặt `PYTHONUTF8=1` để không lỗi `UnicodeEncodeError` khi chạy trong Git Bash trên Windows.
- `align.py`: số có dấu chấm ngăn nghìn (12.600, 2.000.000) đếm đúng số âm tiết đọc ("mười hai nghìn sáu trăm"), dấu `%` tính là "phần trăm".
- `kiem_tra.py`: cảnh báo ảnh trùng theo nội dung nhìn thấy (dHash), bắt được ảnh giống hệt nhưng khác file và ảnh trùng góc chụp.
- `compose.py ... test` khi `video` còn là `random`: báo rõ phải chạy `chon_video_nen.py` trước.
- `compose.py`: tiêu đề quá dài (không vừa một dòng ở cỡ 56) tự xuống 2 dòng thay vì bị cắt mất hai đầu; thẻ chương dài tự thu nhỏ chữ cho vừa khung; `"start": 3.0` (số thực) không còn lỗi `TypeError`; `crop` vượt kích thước ảnh được cắt lại cho vừa và cảnh báo (trước đây ra vùng đen); chế độ `test` không lỗi khi rơi đúng khung cuối của video nền.
- `align.py`: ngưỡng im lặng tự thích nghi: giọng thu mic có tiếng ồn nền (trước đây không thấy khoảng lặng nào) và giọng quá nhỏ (trước đây dừng hẳn với lỗi "khong thay tieng noi") đều căn đúng; giọng TTS sạch vẫn dùng −35 dB như cũ.
- `kiem_tra.py`: cảnh báo `crop` vượt ảnh; mốc dạng số thực được tính khi kiểm tra số câu.

## Giao diện mặc định
Vàng đen + glitch chuyển cảnh + 2.5D (bản v5). Muốn kiểu khác: `"style": "esport"` (xem `templates/project_esport.json`), tắt hiệu ứng bằng `"glitch": false`, `"d3": false`.

## Video nền RPReplay
`assets/video_nen/nen_07_rpreplay_cfl.mp4` (bản gốc 304 MB, quay màn hình điện thoại; mã hóa lại rộng 1320 px (vừa khung hình 1080×608), bỏ tiếng, ~35 MB để dưới giới hạn 100 MB của GitHub).
