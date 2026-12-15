import math, cairocffi as cairo

CREAM = (0.965, 0.925, 0.851)
RED = (0.55, 0.12, 0.17)
GOLD = (0.80, 0.60, 0.26)
INK = (0.24, 0.16, 0.12)

def text_center(cr, s, size, y, color, cx, face="Noto Serif CJK KR Black", bold=True, stroke=True):
    cr.select_font_face(face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    adv = cr.text_extents(s)[4]
    cr.move_to(cx - adv / 2, y); cr.text_path(s)
    cr.set_source_rgb(*color); cr.fill_preserve()
    if bold and stroke:
        cr.set_line_width(size * 0.035); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()
    else:
        cr.new_path()
    return adv

def quote(cr, x, y, size, color, opening=True):
    """둥근 따옴표 한 쌍 (말풍선 대신 '속마음 이야기' 느낌)"""
    cr.set_source_rgb(*color)
    for dx in (0, size * 0.9):
        cx = x + dx
        cr.arc(cx, y, size * 0.32, 0, 2 * math.pi); cr.fill()
        cr.set_line_width(size * 0.16); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if opening:
            cr.move_to(cx - size * 0.25, y - size * 0.05)
            cr.curve_to(cx - size * 0.3, y - size * 0.6, cx, y - size * 0.85, cx + size * 0.3, y - size * 0.9)
        else:
            cr.move_to(cx + size * 0.25, y + size * 0.05)
            cr.curve_to(cx + size * 0.3, y + size * 0.6, cx, y + size * 0.85, cx - size * 0.3, y + size * 0.9)
        cr.stroke()

# ---------- 프로필 사진 800x800
S = 800
sf = cairo.ImageSurface(cairo.FORMAT_RGB24, S, S); cr = cairo.Context(sf)
cr.set_source_rgb(*RED); cr.paint()
cr.set_source_rgb(*CREAM); cr.arc(S / 2, S / 2, 330, 0, 2 * math.pi); cr.fill()
cr.set_source_rgb(*GOLD); cr.set_line_width(6); cr.arc(S / 2, S / 2, 310, 0, 2 * math.pi); cr.stroke()
quote(cr, 190, 238, 30, GOLD, True)
quote(cr, 548, 625, 30, GOLD, False)
text_center(cr, "인생", 160, 378, RED, S / 2)
text_center(cr, "속내", 160, 560, RED, S / 2)
sf.write_to_png("icon.png")

# ---------- 배너 2560x1440 (가운데 1546x423 이 모든 기기에 보임)
W, H = 2560, 1440
sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); cr = cairo.Context(sf)
cr.set_source_rgb(*CREAM); cr.paint()
cr.set_source_rgb(*RED); cr.rectangle(0, 0, W, 470); cr.fill(); cr.rectangle(0, H - 470, W, 470); cr.fill()
cr.set_source_rgb(*GOLD); cr.rectangle(0, 470, W, 8); cr.fill(); cr.rectangle(0, H - 478, W, 8); cr.fill()
adv = text_center(cr, "인생속내", 170, 700, RED, W / 2, face="Noto Serif CJK KR", stroke=False)
quote(cr, W / 2 - adv / 2 - 150, 600, 50, GOLD, True)
quote(cr, W / 2 + adv / 2 + 60, 640, 50, GOLD, False)
text_center(cr, "겉으로는 몰랐던 우리네 속사정 이야기", 62, 810, INK, W / 2, face="Noto Serif CJK KR", bold=False)
text_center(cr, "매일 밤 · 감동 사연 · 사이다 사연 · 오디오북", 46, 890, GOLD, W / 2, face="Noto Sans CJK KR", stroke=False)
sf.write_to_png("banner.png")
