"""Draws the daily 1080x1350 fortune image for one schedule entry."""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIGNS = ["牡羊", "金牛", "雙子", "巨蟹", "獅子", "處女", "天秤", "天蠍", "射手", "摩羯", "水瓶", "雙魚"]
GLYPHS = "♈♉♊♋♌♍♎♏♐♑♒♓"
FONT_DIRS = ["/usr/share/fonts/opentype/noto", "/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/dejavu"]
GOLD, WHITE, GREY, LINE, DIM = "#e8c476", "#f0eee6", "#aaacc8", "#5a5478", "#464a70"


def _find(names):
    for d in FONT_DIRS:
        for n in names:
            p = Path(d) / n
            if p.exists():
                return str(p)
    raise FileNotFoundError(f"font not found: {names}")


def font(kind, size):
    if kind == "serif":
        return ImageFont.truetype(_find(["NotoSerifCJK-Bold.ttc"]), size, index=3)   # TC face
    if kind == "sym":
        return ImageFont.truetype(_find(["DejaVuSans.ttf"]), size)
    name = {"regular": "NotoSansCJK-Regular.ttc", "medium": "NotoSansCJK-Medium.ttc"}[kind]
    try:
        return ImageFont.truetype(_find([name]), size, index=3)
    except FileNotFoundError:
        return ImageFont.truetype(_find(["NotoSansCJK-Regular.ttc"]), size, index=3)


def star(d, cx, cy, r, fill):
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r * 0.42 if i % 2 else r
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def render(e, out_path):
    W, H, S = 1080, 1350, 2   # draw at 2x, downsample for smooth edges
    img = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(img)
    top, bot = (10, 13, 40), (28, 21, 78)
    for y in range(H * S):
        t = y / (H * S - 1)
        d.line([(0, y), (W * S, y)], fill=tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    rnd = random.Random(e["d"])
    for _ in range(150):
        x, y = rnd.random() * W * S, rnd.random() * H * S
        s = (2 if rnd.random() < .25 else 1) * S
        v = int(120 + rnd.random() * 110)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(v, v, min(255, v + 25)))
    glow = Image.new("RGB", img.size, (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r_, a in ((170, 12), (140, 22), (110, 34), (88, 46)):
        gd.ellipse([(910 - r_) * S, (150 - r_) * S, (910 + r_) * S, (150 + r_) * S], fill=(a * 2, int(a * 1.7), a))
    from PIL import ImageChops, ImageFilter
    img = ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(24 * S)))
    d = ImageDraw.Draw(img)
    d.ellipse([(910 - 66) * S, (150 - 66) * S, (910 + 66) * S, (150 + 66) * S], fill=GOLD)
    d.ellipse([(950 - 66) * S, (135 - 66) * S, (950 + 66) * S, (135 + 66) * S], fill="#0d0f30")

    def text(xy, s, f, fill, anchor="ls"):
        d.text((xy[0] * S, xy[1] * S), s, font=f, fill=fill, anchor=anchor)

    mo, dd = int(e["d"][5:7]), int(e["d"][8:])
    text((80, 100), "S I G N A L   D A I L Y", font("medium", 26 * S), GOLD)
    text((76, 196), f"{mo}/{dd}（{e['w']}）今日運勢", font("serif", 76 * S), WHITE)
    text((80, 258), f"月亮在{e['m']}座", font("medium", 38 * S), GOLD)
    th, f29 = e["th"].split("\n")[0], font("regular", 29 * S)
    while d.textlength(th, font=f29) > 760 * S and len(th) > 4:
        th = th[:-2] + "…"
    text((80, 308), th, f29, GREY)
    d.rectangle([80 * S, 332 * S, 1000 * S, 334 * S], fill=LINE)
    y0, rh = 344, 63
    stars = dict(e["r"])
    f37, fsym, f26 = font("medium", 37 * S), font("sym", 40 * S), font("medium", 26 * S)
    for i, s in enumerate(SIGNS):
        cy = y0 + i * rh + rh / 2
        is_top, is_low = s in e["top"], s in e["low"]
        if is_top:
            d.rounded_rectangle([64 * S, (cy - 27) * S, 1016 * S, (cy + 27) * S], radius=13 * S, fill="#2e284e")
        text((112, cy + 2), GLYPHS[i], fsym, GOLD, "mm")
        text((160, cy), s + "座", f37, WHITE, "lm")
        for j in range(5):
            star(d, (470 + j * 60) * S, cy * S, 21 * S, GOLD if j < stars[s] else DIM)
        if is_top or is_low:
            d.rounded_rectangle([826 * S, (cy - 20) * S, 992 * S, (cy + 20) * S], radius=20 * S,
                                fill=GOLD if is_top else "#545882")
            text((909, cy), "整體最旺" if is_top else "宜低調", f26, "#1e1832" if is_top else WHITE, "mm")
    fy = y0 + 12 * rh + 12
    d.rectangle([80 * S, fy * S, 1000 * S, (fy + 2) * S], fill=LINE)
    f29m, f31 = font("medium", 29 * S), font("medium", 31 * S)
    for label, names, x, y in (("財運最旺", e["wealth"], 80, fy + 48), ("戀愛最旺", e["love"], 560, fy + 48),
                               ("事業最旺", e["career"], 80, fy + 100)):
        text((x, y), label, f29m, GOLD, "lm")
        text((x + 134, y), "・".join(names), f31, WHITE, "lm")
    text((560, fy + 100), "幸運", f29m, GOLD, "lm")
    d.ellipse([(650 - 17) * S, (fy + 99 - 17) * S, (650 + 17) * S, (fy + 99 + 17) * S], fill=e["hx"], outline=WHITE, width=2 * S)
    text((680, fy + 100), f"{e['c']}・{e['n']}", f31, WHITE, "lm")
    fy += 140
    d.rectangle([80 * S, fy * S, 1000 * S, (fy + 2) * S], fill=LINE)
    text((80, fy + 44), "12 星座的今日詳解在留言", font("regular", 26 * S), GREY, "lm")
    text((1000, fy + 44), "@signal2day", font("medium", 28 * S), GOLD, "rm")
    img.resize((W, H), Image.LANCZOS).save(out_path, "JPEG", quality=92)
    return out_path


if __name__ == "__main__":
    import json, sys
    date = sys.argv[1]
    entry = next(x for x in json.loads((Path(__file__).parent / "schedule.json").read_text()) if x["d"] == date)
    print(render(entry, sys.argv[2] if len(sys.argv) > 2 else f"{date}.jpg"))
