"""Info cards in the same style as assets/cu/lo_trinh.png (dark body, red header, yellow figures)."""
from PIL import Image, ImageDraw, ImageFont
W=1000; BG=(18,20,26); RED=(150,20,20); YEL=(255,214,60); WHT=(255,255,255); GRY=(150,155,165)
AN='/home/claude/repo/fix/assets/fonts/Anton-Regular.ttf'
FR='/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Regular.ttf'
FB='/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Bold.ttf'
F=lambda p,s: ImageFont.truetype(p,s)
def wrap(d,text,font,maxw):
    out=[];cur=''
    for w in text.split():
        t=(cur+' '+w).strip()
        if d.textlength(t,font=font)<=maxw: cur=t
        else: out.append(cur); cur=w
    if cur: out.append(cur)
    return out
def card(name,header,blocks,source):
    """blocks: list of (kind,text) kind in big(yellow Anton), line(white), small(grey), bullet"""
    d0=ImageDraw.Draw(Image.new('RGB',(W,10)))
    items=[];y=110
    for kind,text in blocks:
        if kind=='big': f=F(AN,92); col=YEL; gap=26
        elif kind=='mid': f=F(AN,60); col=YEL; gap=22
        elif kind=='line': f=F(FB,44); col=WHT; gap=18
        elif kind=='bullet': f=F(FB,46); col=WHT; gap=20; text='•  '+text
        else: f=F(FR,36); col=GRY; gap=14
        lines=wrap(d0,text,f,W-90)
        for ln in lines:
            items.append((ln,f,col,y)); y+=int(f.size*1.22)
        y+=gap
    H=y+90
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,88),fill=RED); d.text((45,44),header,font=F(AN,50),fill=WHT,anchor='lm')
    for ln,f,col,yy in items: d.text((45,yy),ln,font=f,fill=col)
    d.text((45,H-48),source,font=F(FR,30),fill=(110,115,125),anchor='lm')
    im.save(f'cards/{name}.png'); print(name,im.size)
G='Nguồn: GameK, 06/12/2026'
card('a_thong_bao','THÔNG BÁO VẬN HÀNH CFL VIỆT NAM',[('big','06/12/2026'),('line','Fanpage CFL VN đăng thông báo vận hành'),('line','sau khoảng một năm hoạt động')],G)
card('b_aceon','BẢN ĐÔNG NAM Á (CFL SEA)',[('mid','16/12/2025'),('line','Ra mắt, do Level Infinite phát hành'),('mid','HIỆN NAY'),('line','Chuyển sang nhà phát hành mới:'),('big','AceOn Games')],'Nguồn: GameK 06/12/2026; báo chí Đông Nam Á')
card('c_so_phan','NGƯỜI CHƠI VIỆT ĐẶT CÂU HỎI',[('big','MÁY CHỦ VIỆT NAM'),('big','SẼ RA SAO?'),('small','Nhiều người lo vì bản Đông Nam Á đổi nhà phát hành')],G)
card('d_ban_3_0','BẢN 3.0 — 28/04/2026',[('bullet','ZombAI (Thung Lũng Tử Thần)'),('bullet','Đấu Đơn - Sniper'),('bullet','Chế độ Ghost'),('bullet','Đối Đầu Đỉnh Cao')],'Nguồn: cfl.vnggames.com, thông báo 25/04/2026')
card('e_doc_lap','HAI BẢN HOẠT ĐỘNG ĐỘC LẬP',[('mid','CFL VIỆT NAM'),('line','Do VNGGames phát hành'),('mid','CFL ĐÔNG NAM Á'),('line','Do AceOn Games phát hành')],'Nguồn: thông báo của CFL VN, qua GameK 06/12/2026')
card('f_may_chu','CAM KẾT 1: MÁY CHỦ',[('big','LIÊN TỤC'),('line','Máy chủ CFL Việt Nam vận hành liên tục, không gián đoạn')],G)
card('g_tai_khoan','CAM KẾT 2: TÀI KHOẢN',[('big','GIỮ NGUYÊN'),('line','Dữ liệu tài khoản được bảo toàn:'),('bullet','Kho vũ khí'),('bullet','Nhân vật'),('bullet','Xu CF')],G)
card('h_thanh_toan','CAM KẾT 3: THANH TOÁN',[('big','VẪN HOẠT ĐỘNG'),('line','Cổng thanh toán và các gói khuyến mãi tiếp tục hoạt động theo thỏa thuận giữa VNG và Tencent')],G)
card('i_lo_trinh','CAM KẾT 4: LỘ TRÌNH',[('big','2027 VÀ SAU ĐÓ'),('line','Giữ lộ trình cập nhật phiên bản và chăm sóc khách hàng')],G)
card('j_moc','CAM KẾT ĐẾN KHI NÀO?',[('mid','NĂM 2027'),('line','Có cam kết cụ thể'),('mid','CÁC NĂM SAU'),('line','Chỉ cam kết chung, chưa có mốc nào')],G)
card('k_binh_luan','GAME THỦ BÌNH LUẬN',[('line','Có người đùa rằng:'),('big','ĐÓNG CỬA THÌ CHỈ CÓ VÀI DÒNG XIN LỖI'),('small','Diễn đạt lại ý một bình luận dưới bài viết')],G)
card('l_loi','VẪN CÒN TỒN TẠI',[('bullet','Giật lag'),('bullet','Tốc biến'),('bullet','Văng game'),('line','Chưa được khắc phục triệt để')],G)
card('m_tin_vng','NHIỀU NGƯỜI VẪN TIN VNG',[('line','Vì đội ngũ đã'),('bullet','Sửa lỗi'),('bullet','Hỗ trợ nhanh'),('line','trong hơn một năm qua')],G)
card('n_khong_dong','THÔNG BÁO NÀY LÀ GÌ?',[('big','LỜI CAM KẾT VẬN HÀNH'),('line','Thông báo không nói game sắp đóng cửa')],G)
