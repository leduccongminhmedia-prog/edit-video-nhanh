# video-ke-chuyen-gameplay

Dựng video Shorts dọc 1080×1920 kể chuyện/phân tích nền video gameplay: giọng đọc, ảnh minh họa bật lên đúng câu, tiêu đề cố định, thẻ chương mục, phụ đề tô sáng từng từ, nhạc nền tự giảm khi có lời. Dựng bằng Python + ffmpeg. Thư mục này cũng là một Claude skill (`SKILL.md`).

```bash
pip install numpy opencv-python Pillow     # cần ffmpeg có libass và font Anton
cp -r templates myproj                      # sửa myproj/script.txt và myproj/project.json, ảnh để trong myproj/assets/
scripts/build.sh myproj giong.mp3 1.15 nhac.mp3
python3 scripts/compose.py myproj/project.json test 0 3 6   # xem thử (sau khi đã căn câu)
```

| File | Việc |
|---|---|
| scripts/align.py | căn từng câu theo khoảng lặng của giọng đọc |
| scripts/subs.py | phụ đề ASS một dòng, tô sáng từng từ |
| scripts/compose.py | dựng khung hình: nền mờ, video gameplay, thẻ ảnh, tiêu đề, thẻ chương, rồi mã hóa kèm phụ đề và âm thanh |
| scripts/mix.py | trộn giọng, nhạc nền có ducking, tiếng vút/đập |
| scripts/build.sh | chạy cả quy trình |
