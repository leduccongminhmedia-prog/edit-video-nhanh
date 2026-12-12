---
name: video-ke-chuyen-gameplay
description: Dựng video Shorts dọc 1080x1920 kể chuyện / phân tích một chủ đề game bằng giọng đọc, nền là video gameplay (tắt tiếng), chèn ảnh minh họa đúng lúc, tiêu đề cố định, thẻ chương mục, phụ đề tô sáng từng từ và nhạc nền tự giảm khi có lời.
---

# Video kể chuyện dọc nền gameplay

Dùng khi cần dựng video dọc dạng "vì sao…", "chuyện gì đã xảy ra với…", "top lý do…", với các đầu vào sau:

* một video gameplay ngang (âm thanh gốc sẽ bị tắt);

* một file giọng đọc;

* một file nhạc nền;

* vài ảnh minh họa (ảnh chụp màn hình, bình luận, thông báo, ảnh báo chí).

## Bố cục khung hình

* Trên cùng là **tiêu đề cố định** (`title`), có thể tô màu nhấn một phần.

* Ngay dưới tiêu đề là **thẻ chương mục** (`chips`), ví dụ "NGUYÊN NHÂN 1: …". Thẻ bật lên ở câu mở đầu của mỗi phần (giọng đọc không đọc tên phần) và giữ nguyên đến thẻ sau. Thẻ có chữ rỗng thì ẩn thẻ.

* Giữa khung là **video gameplay** 1080×608, có viền màu nhấn.

  * Video **tạm dừng khi ảnh minh họa che lên** (`pause_footage_on_shots`, mặc định bật), nên video nền ngắn hơn giọng đọc vẫn thường đủ dùng.

  * Nếu vẫn hết, video được **biến tấu khi lặp**: lượt sau zoom cận và bắt đầu từ một đoạn khác (đổi bằng `loop_variants`: danh sách `{"zoom": 1.18, "start": 0.5}`, `start` là tỉ lệ độ dài video).

* Đến đoạn có ảnh, **ảnh minh họa** (`shots`) bật lên thành thẻ bo góc thay cho video, rồi đứng yên (không zoom chậm để thẻ không bị rung).

* **Nền** là chính video gameplay làm mờ, tối đi.

* **Phụ đề** nằm dưới video: một dòng tối đa 5 từ, tô vàng từng từ khi đọc tới.

* Dưới đáy có **thanh tiến độ**.

* **Âm thanh:** giọng đọc, nhạc nền tự giảm khi có lời, tiếng vút mỗi lần đổi ảnh, tiếng đập mỗi lần đổi chương.

## Chế độ tự chủ (khi người dùng chỉ nói "làm video" hoặc "tự nghĩ chủ đề")

Làm lần lượt, không hỏi lại những gì tự quyết được:

1. **Đọc repo/skill này**, rồi xin quyền máy ngay một lần: `device_request_folder_access` cho thư mục Downloads (và thư mục dự án nếu có). Sau đó mới làm tiếp.

2. **Tra tin CFL mới nhất** (WebSearch, WebFetch; trang cfl.vnggames.com và bài GameK mở bằng trình duyệt tích hợp nếu WebFetch bị chặn). Chỉ dùng ngày tháng, con số có trong nguồn; ghi lại link.

3. **Đưa 3–5 ý tưởng chủ đề** (tin hot, so sánh CFL với game khác, CFL bản VN với bản Trung/ĐNA, "vì sao…"), mỗi ý một dòng kèm nguồn. Người dùng bảo "tự nghĩ" thì tự chọn một ý rồi làm luôn, nói rõ đã chọn ý nào.

4. **Viết lời thoại** (quy tắc ở bước 1 bên dưới) và gửi cho người dùng. Nếu môi trường có công cụ TTS thì tạo trực tiếp file giọng, còn không thì nhờ người dùng tạo file mp3 trên ElevenLabs rồi gửi lại. Không đoán tốc độ đọc, đo lại từ file thật.

5. **Ưu tiên ảnh thật, sát lời, tuyệt đối không trùng ảnh**: chủ động tìm ảnh khớp trực tiếp với từng ý/sự kiện trong lời thoại (từ bài báo, trang chủ và kho `assets/`), mỗi ảnh chỉ dùng một lần và phải xem trực quan trước khi dựng để loại bỏ ảnh trùng file hoặc trùng góc chụp (kể cả khi lấy từ hai nguồn khác nhau). Cụ thể khi lấy qua trình duyệt tích hợp: lấy từ bài báo/trang chính thức qua trình duyệt tích hợp (fetch → blob → thẻ `a[download]`, tên file bắt đầu `cfl_`), **mỗi lần gọi chỉ tải 1 ảnh** (tải nhiều ảnh trong một lần chỉ nhận 2 ảnh đầu), rồi `device_stage_files` đúng đường dẫn từng file. Được phép vẽ thẻ thông tin (Pillow, font Anton) nhưng chỉ khi không có ảnh thật, hoặc ảnh tìm được lan man, không rõ ý. Thẻ chỉ ghi lại đúng nội dung có trong nguồn, không thêm ý. Câu nào không có ảnh lẫn thẻ hợp lý thì để gameplay chạy. Cuối cùng nói rõ câu nào dùng ảnh thật, câu nào dùng thẻ vẽ.

6. **Nền**: dùng video người dùng gửi (thêm vào `assets/video_nen/`), không có thì `"video": "random"`.

7. **Dựng, xem lại khung hình đối chiếu phụ đề, gửi video.** Cuối cùng báo câu nào có ảnh thật, câu nào chỉ có gameplay, nguồn của từng ý.
   Việc đẩy lên GitHub do người dùng tự làm.

## Phong cách mặc định (PHẢI dùng nếu người dùng không nói khác)

Giao diện chuẩn của kênh là **vàng đen + glitch chuyển cảnh + 2.5D** (bản v5): tiêu đề trắng/vàng, thẻ chương vàng bo tròn, khung gameplay viền vàng bo góc, ảnh lật 3D khi vào, chớp trắng/tách màu RGB mỗi lần chuyển cảnh, chữ tiêu đề nổi khối, hạt sáng trôi chậm. Dùng `templates/project.json` (đã bật sẵn `"glitch": true, "d3": true`, `accent` vàng 255,214,60), **không** thêm `style`, `font`, `bg_tint`, `panel_style`, `chip_style`, `polish`.
Chỉ đổi sang phong cách khác khi người dùng yêu cầu rõ: `"style": "esport"` (đỏ-thép, xem bên dưới), hoặc tắt hiệu ứng bằng `"glitch": false` / `"d3": false`. Đừng tự chọn esport chỉ vì có sẵn file mẫu.

## Quy trình

1. **Lời thoại**

   * Nếu phải tự viết: tra nguồn trước, mỗi ý phải có nguồn hoặc lấy từ ảnh người dùng gửi.

   * Câu đầu là hook khoảng 3 giây.

   * Bố cục rõ ràng: hook, câu hỏi, các phần nội dung, chốt lại, rồi kêu gọi bình luận.

   * **Không đọc tên phần trong lời thoại**: không viết các câu kiểu "Phần 1, …", "Phần thứ hai…", "Nguyên nhân thứ nhất…". Tên phần chỉ hiện thành thẻ chương mục (`chips`) trong video. Đặt `"at"` của mỗi thẻ vào câu mở đầu nội dung của phần đó (ví dụ câu "Trước đó, game bắn súng…" mang thẻ "PHẦN 1: …"). Khi gửi lời thoại cho người dùng duyệt, ghi riêng bên dưới: tên từng thẻ và câu mà thẻ bật lên.

   * Viết số bằng chữ số (2017, 2,4 tỷ, 100 triệu, 1GB), không viết thành chữ, để tiết kiệm ký tự khi tạo giọng. Ước lượng khoảng 3,8 từ mỗi giây ở tốc độ ×1.1. Bước căn câu tự quy đổi chữ số ra số âm tiết đọc thật (2017 = 6 âm tiết) để phụ đề không bị trễ so với giọng.

   * Không chèn câu rào đón kiểu "chưa có số liệu…" nếu người dùng không muốn.

   * Lưu vào `script.txt`, mỗi câu một dòng. Gửi lời thoại cho người dùng dạng văn bản thường, mỗi câu một dòng.

2. **Ảnh minh họa**

   * **Không dùng trùng ảnh**: mỗi ảnh chỉ xuất hiện một lần trong toàn bộ `shots`; phải kiểm tra trực quan toàn bộ ảnh đã chọn để loại bỏ ảnh trùng file hoặc trùng nội dung/góc chụp (dù tải từ các nguồn báo khác nhau).

   * **Chủ động tìm ảnh sát lời thoại**: ngoài kho `assets/` có sẵn, tự tìm thêm ảnh báo chí, ảnh sự kiện, ảnh ingame khớp trực tiếp với nhân vật, chế độ, con số hoặc cột mốc được nhắc trong từng câu.

   * Xem từng ảnh rồi ghép vào câu có nội dung khớp nhất. Ví dụ: ảnh thông báo khóa tài khoản đặt vào câu nói về án phạt; ảnh bình luận đặt vào câu nói về phản ứng cộng đồng.

   * Một câu dài có thể chia cho hai ảnh, đổi ảnh tại một từ khóa trong câu.

   * Ảnh có logo hay watermark ở góc thì cắt bằng khóa `crop` \[x0, y0, x1, y1\].

   * Đoạn không có ảnh thì để video gameplay chạy.

3. **project.json** (khung mẫu ở `templates/`)

   * `video`: video gameplay. Tùy chọn `video_offset` (giây bắt đầu).

     * Người dùng gửi video nền mới thì dùng video đó, đồng thời thêm nó vào `assets/video_nen/` (mã hóa lại: bỏ tiếng, rộng 960, crf 32) để lần sau còn dùng.

     * Người dùng không gửi video mới thì đặt `"video": "random"`: `build.sh` gọi `scripts/chon_video_nen.py` để chọn ngẫu nhiên một video trong `assets/video_nen/`. Muốn xem thử trước khi dựng thì chạy `python3 scripts/chon_video_nen.py project.json` trước; thêm `--doi` để đổi sang video khác.

   * **Phong cách phụ, chỉ dùng khi người dùng yêu cầu** (`templates/project_esport.json`): `"style": "esport"` bật giao diện esports (nền thép tối, nhấn đỏ, thẻ chương hình bình hành trượt vào, khung góc HUD, nhãn LIVE và đồng hồ trên khung gameplay, hiệu ứng chớp trắng + tách màu RGB + rung khi chuyển cảnh, thanh tiến độ có vạch chương). Chỉnh màu bằng `accent`, `bg_tint`, `bg_dim`, `card_border`, `chip_text`, `title_stroke`; phụ đề bằng `sub_hi`, `sub_spoken`, `sub_upcoming`, `sub_outline`, `sub_font_name` (kèm `font`: file Inter-Black.otf có sẵn, đủ dấu tiếng Việt). Các kiểu nhỏ lẻ: `panel_style` (`bars`|`rounded`), `chip_style` (`box`|`pill`). Không khai thì giữ giao diện vàng-đen cũ.

   * **Hiệu ứng** (đều tùy chọn, giữ nguyên bố cục gốc): `"glitch"` (mặc định bật; `false` để tắt) thêm chớp trắng, tách màu RGB, nhiễu dải và rung mỗi lần đổi ảnh/chương/quay về gameplay. `"d3"` (mặc định bật; `false` để tắt) là 2.5D: ảnh và khung gameplay lật theo trục Y khi vào, lắc nhẹ trong không gian 3D, quay đi khi ra; chữ tiêu đề nổi khối; nền dịch chuyển theo thị sai và có hạt sáng bay chậm.

   * `fit`: `"cover"` (mặc định: cắt cho video đầy khung, không còn viền đen) hoặc `"contain"` (giữ nguyên cả khung hình, chừa viền đen nếu clip không phải 16:9). `crop_video`: `"auto"` (mặc định, tự cắt viền đen có sẵn trong clip), `"off"`, hoặc `"x:y:w:h"`.

   * `sub_y`: vị trí dọc của phụ đề; không khai thì tự đặt dưới khung video theo `panel_cy`. `threads`: số luồng dựng (mặc định tối đa 4).

   * `title`: chuỗi, hoặc danh sách `[chữ, "w"|"a"|[r,g,b]]` ("a" là màu nhấn `accent`).

   * `chips`: `{"at": mốc, "text": "..."}`.

   * `shots`: `{"img": "assets/x.png", "start": mốc, "end": mốc?, "crop": [...]?}`. Không có `end` thì ảnh hiện hết câu bắt đầu.

   * **Mốc thời gian** có ba dạng:

     * số câu `k`: tính từ đầu câu k, hoặc đến hết câu k nếu dùng cho `end`;

     * `[k, "từ khóa"]`: lúc giọng đọc **bắt đầu** từ khóa đó trong câu k (dùng cho `end` cũng vậy: ảnh đổi ngay tại từ khóa, không đợi đọc xong từ);

     * `{"t": giây}`: số giây cụ thể.

   * Các khóa phụ:

     * `accent`: màu nhấn;

     * `music_gain`: độ lớn nhạc nền, mặc định 0.2;

     * `tail`: số giây thêm sau câu cuối;

     * `panel_cy`, `card_box`, `title_y`, `chip_y`: chỉnh vị trí.

4. **Xem thử**

   * Căn câu trước: chạy `align.py` hoặc chạy `build.sh` một lần.

   * Chạy `python3 scripts/compose.py project.json test 0 3 8 14`. Lệnh này tạo `render/contact.jpg` gồm khung hình giữa các câu đã chọn. Ảnh này không có phụ đề.

   * Kiểm tra: ảnh có đúng câu không, thẻ chương có đè lên ảnh không, chữ có bị lỗi font (ô vuông) không.

5. **Dựng**: `scripts/build.sh <thư mục dự án> giong.mp3 1.1 nhac.mp3`

   * Lệnh này tăng tốc giọng (atempo, giữ cao độ), căn câu theo khoảng lặng, tạo phụ đề ASS, trộn âm thanh, rồi dựng và ghép phụ đề trong một lần mã hóa.

   * Trước khi dựng, `build.sh` chạy `scripts/kiem_tra.py` (ffmpeg, thư viện, font, ảnh, video nền) và in **ước tính thời gian dựng** (`compose.py project.json estimate`, sai số khoảng 10%); lúc dựng có đếm ngược thời gian còn lại. Thời gian dựng khoảng 1,7 lần độ dài video trên máy 2 nhân (video 1 phút 45 giây mất khoảng 3 phút).

   * Video ra 30fps.

6. **Bàn giao**

   * Gửi video kèm vài dòng: thời lượng; ảnh nào nằm ở đoạn nào; video gameplay có bị lặp không (khi lặp, lúc dựng sẽ in dòng `footage ran out`).

   * Ghi chú rằng thời điểm đổi ảnh được căn theo khoảng lặng, có thể lệch khoảng nửa giây.

   * Nếu được hỏi nguồn, gửi link nguồn theo từng phần của lời thoại.

## Tài nguyên có sẵn (`assets/`)

* `assets/cu/`: ảnh giao diện bản cũ, đã xoá watermark.

* `assets/moi/`: ảnh giao diện bản mới, gồm sảnh, chế độ chơi, thông báo và banner sự kiện.

* `assets/ff/`: ảnh Free Fire (bản 2017, logo 111dots, hợp tác Squid Game và Naruto, SECRET WAG vô địch FFWS SEA 2026) và thẻ số liệu (1GB RAM, doanh thu Garena 2025, so sánh CFL và Free Fire cùng ra mắt 2017).

* `assets/trung/`: ảnh bản Trung Quốc (CF Mobile / 穿越火线：枪战王者): lễ kỷ niệm 10 năm, màn hình 450 triệu người đăng ký, CFML, chế độ sinh tồn 荒岛特训, thông báo thu hồi vũ khí.

* `assets/nhac_nen/nhac_nen.mp3`: nhạc nền mặc định. Truyền vào tham số thứ tư của `build.sh`.

* `assets/moi/cfl_gamek_*.jpg`, `cfl_v3_*.jpg`: ảnh thật tháng 12/2026 (thông báo vận hành VNG/AceOn, cam kết vận hành 2027, bình luận game thủ, chế độ Ghost và Đấu Đơn Sniper của bản 3.0). Nguồn: bài GameK ngày 06/12/2026 và trang tin CFL.

* `assets/video_nen/`: các video bắn súng làm nền (đã bỏ tiếng). Mặc định chọn ngẫu nhiên bằng `"video": "random"`; khi người dùng gửi video mới thì dùng video đó và thêm vào thư mục này.

* Ảnh mới người dùng gửi thì xếp vào `cu/` hoặc `moi/` theo phiên bản game. Ảnh có watermark phải xoá trước khi dùng (inpaint vùng logo).

## Lưu ý

* Thời gian từng từ là ước lượng theo khoảng lặng, không dùng nhận dạng giọng nói. Điểm cắt câu rơi vào các khoảng nghỉ dài, nên giọng đọc cần ngắt rõ giữa các câu.

* Font Anton có tiếng Việt nhưng thiếu một số ký hiệu (▸, ✓, ★). Dùng chữ hoặc dấu hai chấm thay thế.

* Ảnh nhỏ được phóng tối đa 2.2 lần. Ảnh quá nhỏ sẽ mờ, nên xin ảnh gốc lớn hơn.

## Yêu cầu

Python 3 với numpy, opencv-python, Pillow; ffmpeg có libass; font Anton (kèm sẵn ở `assets/fonts/Anton-Regular.ttf` qua `fontpath.py`, đổi bằng khóa `font`).
