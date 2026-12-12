"""Info cards in the same style as assets/cu/lo_trinh.png (dark body, red header, yellow figures)."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
from fontpath import find_font

HERE = os.path.dirname(os.path.abspath(__file__))
W = 1000; BG = (18, 20, 26); RED = (150, 20, 20); YEL = (255, 214, 60); WHT = (255, 255, 255); GRY = (150, 155, 165)

def _pick_font(cands, fallback):
    for c in cands:
        if c and os.path.exists(c): return c
    return fallback

AN = find_font()
INTER = os.path.join(HERE, '..', 'assets', 'fonts', 'Inter-Black.otf')
FR = _pick_font([
    '/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Regular.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    INTER,
], AN)
FB = _pick_font([
    '/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    INTER,
], AN)

F = lambda p, s: ImageFont.truetype(p, s)

def wrap(d, text, font, maxw):
    out = []; cur = ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) <= maxw: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out

def card(name, header, blocks, source, out_dir='cards'):
    """blocks: list of (kind, text) kind in big(yellow Anton), mid(yellow Anton), line(white), small(grey), bullet"""
    os.makedirs(out_dir, exist_ok=True)
    d0 = ImageDraw.Draw(Image.new('RGB', (W, 10)))
    items = []; y = 110
    for kind, text in blocks:
        if kind == 'big': f = F(AN, 92); col = YEL; gap = 26
        elif kind == 'mid': f = F(AN, 60); col = YEL; gap = 22
        elif kind == 'line': f = F(FB, 44); col = WHT; gap = 18
        elif kind == 'bullet': f = F(FB, 46); col = WHT; gap = 20; text = '•  ' + text
        else: f = F(FR, 36); col = GRY; gap = 14
        lines = wrap(d0, text, f, W - 90)
        for ln in lines:
            items.append((ln, f, col, y)); y += int(f.size * 1.22)
        y += gap
    H = y + 90
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 88), fill=RED); d.text((45, 44), header, font=F(AN, 50), fill=WHT, anchor='lm')
    for ln, f, col, yy in items: d.text((45, yy), ln, font=f, fill=col)
    d.text((45, H - 48), source, font=F(FR, 30), fill=(110, 115, 125), anchor='lm')
    out_path = os.path.join(out_dir, f'{name}.png')
    im.save(out_path); print(name, im.size)
    return out_path

if __name__ == '__main__':
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        out_dir = sys.argv[2] if len(sys.argv) > 2 else 'cards'
        for item in json.load(open(sys.argv[1], encoding='utf-8-sig')):
            card(item['name'], item['header'], item['blocks'], item.get('source', ''), out_dir=out_dir)
    else:
        out_dir = sys.argv[1] if len(sys.argv) > 1 else 'cards'
        G = 'Nguồn: GameK, 06/12/2026'
        card('a_thong_bao', 'THÔNG BÁO VẬN HÀNH CFL VIỆT NAM', [('big', '06/12/2026'), ('line', 'Fanpage CFL VN đăng thông báo vận hành'), ('line', 'sau khoảng một năm hoạt động')], G, out_dir)
