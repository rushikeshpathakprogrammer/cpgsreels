"""Render Reel 014, the quick CPGS GTA V and RDR2 offer."""
import argparse
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
import math
import os
import subprocess
from tempfile import TemporaryDirectory

import cairo

import draw
from draw import W, H, draw_character, fill_stroke, hexc, paint_text, rrect, text_surface
from reelkit import Mixer, backlight, build_timeline, encode, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "assets/logo.png"
PROOF = ROOT / "assets/reel014/delivery_proofs.png"
VOICE = ROOT / "audio/reel014"
CYAN = "#67ECFF"
AMBER = "#FFCF69"
PINK = "#FF8DB3"
MINT = "#7CFFCA"
WHITE = "#F4F5FF"
INK = "#121829"
LINES = [
    ("01", "golu", ()),
    ("02", "nikki", ()),
    ("03", "raju", ()),
    ("04", "golu", ()),
]


def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))


def rounded(c, x, y, w, h, radius, color):
    rrect(c, x, y, w, h, radius)
    c.set_source_rgb(*hexc(color))
    c.fill()


def path(c, points, color, width):
    c.move_to(*points[0])
    for point in points[1:]:
        c.line_to(*point)
    c.set_source_rgb(*hexc(color))
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def dot(c, x, y, radius, color, alpha=1):
    c.arc(x, y, radius, 0, math.tau)
    c.set_source_rgba(*hexc(color), alpha)
    c.fill()


def plate(c, x, y, w, h, color, fill="#19283F", radius=26):
    rounded(c, x + 7, y + 11, w, h, radius, "#0B1326")
    rrect(c, x, y, w, h, radius)
    fill_stroke(c, hexc(fill), 3, hexc(color))


def type_at(c, words, x, y, size, color=WHITE, display=True, max_width=940, gain=1, tilt=0):
    options = dict(font="LuckiestGuy.ttf" if display else "Baloo2.ttf", fill=rgb(color),
                   stroke=rgb(INK), sw=max(2, size // 14) if display else 0, pad=8)
    _, width, _, _ = text_surface(words, size, **options)
    paint_text(c, words, x, y, size, scale=min(gain, max_width / width), rot=tilt, **options)


def text(c, words, y, size, color=WHITE, **kwargs):
    type_at(c, words, 540, y, size, color, **kwargs)


def actor(c, who, x, y, scale, t, mouth, face, arms, gaze=(0, 0), lean=0):
    c.save()
    c.translate(x, y + 5 * math.sin(t * 5 + x))
    c.rotate(lean)
    draw_character(c, who, 0, 0, scale, mouth=mouth, expr=face, t=t,
                   arm=arms, look=gaze, blink=(t + x / 102) % 3.73 < .1)
    c.restore()


@lru_cache(maxsize=2)
def product_art(city):
    """Illustrated genre vignettes behind the two actual listing names."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 810, 268)
    c = cairo.Context(surf)
    colors = ("#304B71", "#121B36", "#DA809D") if city else ("#9D5841", "#292037", "#FFE199")
    g = cairo.LinearGradient(0, 0, 0, 268)
    g.add_color_stop_rgb(0, *hexc(colors[0]))
    g.add_color_stop_rgb(1, *hexc(colors[1]))
    c.set_source(g)
    c.paint()
    dot(c, 666, 81, 44, colors[2], .94)
    if city:
        for i in range(10):
            x = 375 + i * 48
            y = 123 + (i * 31) % 77
            rounded(c, x, y, 38, 155, 2, "#233050")
            for j in range(4):
                dot(c, x + 8 + 12 * (j % 2), y + 12 + 13 * j, 2, AMBER, .68)
        path(c, [(555, 268), (631, 219), (729, 218), (807, 268)], "#12223E", 34)
        path(c, [(655, 267), (690, 240)], "#7D5876", 3)
    else:
        for ink, points in (
            ("#9F5848", [(300, 194), (455, 108), (501, 168), (599, 124), (810, 172)]),
            ("#6E4145", [(354, 200), (524, 163), (580, 192), (718, 110), (810, 179)]),
            ("#362638", [(317, 237), (516, 192), (619, 215), (710, 181), (810, 219)]),
        ):
            c.move_to(*points[0])
            for point in points[1:]:
                c.line_to(*point)
            c.line_to(810, 268)
            c.line_to(points[0][0], 268)
            c.close_path()
            c.set_source_rgb(*hexc(ink))
            c.fill()
    shadow = cairo.LinearGradient(0, 0, 670, 0)
    shadow.add_color_stop_rgba(0, .04, .06, .12, .89)
    shadow.add_color_stop_rgba(.64, .04, .06, .12, .36)
    shadow.add_color_stop_rgba(1, .04, .06, .12, 0)
    c.set_source(shadow)
    c.paint()
    return surf


@lru_cache(maxsize=1)
def backdrop():
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    gradient = cairo.LinearGradient(0, 0, 0, H)
    for stop, color in ((0, "#0F172A"), (.53, "#263657"), (1, "#111829")):
        gradient.add_color_stop_rgb(stop, *hexc(color))
    ctx.set_source(gradient)
    ctx.paint()
    backlight(ctx, 564, 475, 660, hexc(AMBER), .30)
    backlight(ctx, 168, 949, 550, hexc(CYAN), .24)
    backlight(ctx, 915, 1250, 570, hexc(PINK), .24)
    for i in range(12):
        x = 14 + i * 94
        bend = -77 if i % 2 else 77
        path(ctx, [(x, 0), (x, 320 + 57 * i),
                   (x + bend, 420 + 57 * i), (x + bend, H)], "#38486A", 2)
        dot(ctx, x + bend, 420 + 57 * i, 4, CYAN if i % 2 else AMBER, .4)
    return surface


def listing(ctx, y, city, active, t):
    x, width, height = 136, 808, 229
    accent = CYAN if city else AMBER
    if active:
        backlight(ctx, 540, y + 112, 480, hexc(accent), .16 + .045 * math.sin(t * 5))
    plate(ctx, x, y, width, height, accent, "#17243E", 24)
    ctx.save()
    rrect(ctx, x + 3, y + 3, width - 6, height - 6, 21)
    ctx.clip()
    ctx.translate(x, y)
    ctx.scale(1, height / 268)
    ctx.set_source_surface(product_art(city))
    ctx.paint()
    ctx.restore()
    type_at(ctx, "CITY ACTION" if city else "WILD WEST", x + 197, y + 38,
            32, accent, display=False)
    if city:
        type_at(ctx, "GTA V", x + 193, y + 102, 99, WHITE)
    else:
        type_at(ctx, "RED DEAD", x + 215, y + 85, 65, WHITE)
        type_at(ctx, "REDEMPTION 2", x + 215, y + 139, 55, WHITE)
    type_at(ctx, "WINDOWS PC", x + 197, y + 193, 31, accent, display=False)
    dot(ctx, x + width - 32, y + 27, 6, accent, .9 if active else .55)


def trust_scene(ctx, proof, t, u, mouth):
    for x, words, color in (
        (136, "GST REGISTERED", CYAN),
        (552, "UDYAM REGISTERED", MINT),
    ):
        plate(ctx, x, 690, 392, 77, color, "#20324B", 18)
        type_at(ctx, words, x + 196, 729, 39, WHITE, display=False, max_width=372)

    type_at(ctx, "2,000+ CUSTOMERS", 510, 845, 66, AMBER, max_width=690)
    type_at(ctx, "PAST DELIVERY PROOFS ON OUR SITE", 480, 939, 43, MINT, display=False, max_width=675)
    dot(ctx, 881, 885, 74, MINT)
    ctx.save()
    ctx.arc(881, 885, 69, 0, math.tau)
    ctx.clip()
    dot(ctx, 881, 885, 70, "#293D59")
    actor(ctx, "raju", 881, 888, .40, t, mouth, "smirk", ("down", "down"))
    ctx.restore()

    plate(ctx, 136, 1005, 808, 442, MINT, "#192B3E", 23)
    ctx.save()
    rrect(ctx, 146, 1015, 788, 421, 15)
    ctx.clip()
    ctx.translate(145, 1011 - 5 * math.sin(u * 1.9))
    ctx.scale(790 / proof.get_width(), 438 / proof.get_height())
    ctx.set_source_surface(proof)
    ctx.paint()
    ctx.restore()


class Reel014:
    def __init__(self):
        self.timeline = build_timeline(VOICE, LINES, {}, lead=.055, default_gap=.11)
        self.starts = [line["start"] for line in self.timeline]
        self.end = self.timeline[-1]["end"] + .74
        self.mixer = Mixer(self.timeline, self.end, ["golu", "nikki", "raju"])
        self.proof = cairo.ImageSurface.create_from_png(str(PROOF))

    def mix(self, path):
        self.mixer.add(sfx.chaching(), 0, .44)
        self.mixer.add(sfx.pop(), self.starts[1], .32)
        self.mixer.add(sfx.stamp(), self.starts[2] + .13, .41)
        self.mixer.add(sfx.sparkle(), self.starts[3] + .14, .35)
        self.mixer.render(path, bpm=123, music_gain=.25)

    def frame(self, t, cover=False):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        index = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[index])
        c.set_source_surface(backdrop())
        c.paint()
        for i in range(9):
            x = (132 + 172 * i + 25 * math.sin(t * .9 + i)) % W
            y = (437 + 163 * i - t * (20 + i % 3)) % H
            dot(c, x, y, 2 + i % 3, AMBER if i % 2 else CYAN, .18 + .09 * math.sin(i + t * 3))

        text(c, "CHEAP PC GAMES STORE", 288, 72, CYAN)
        text(c, "₹120", 451, 213, AMBER, display=False, gain=1 + .025 * math.sin(u * 4) * math.exp(-u))
        plate(c, 247, 562, 586, 77, AMBER, "#252337", 20)
        text(c, "PER GAME  •  PC OFFLINE", 600, 48, WHITE, display=False, max_width=536)
        if index == 2:
            trust_scene(c, self.proof, t, u, self.mixer.mouth("raju", t))
        else:
            listing(c, 690, True, index != 1, t)
            listing(c, 943, False, index != 1, t)
            if index == 0:
                who, cx, face, arms, accent = "golu", 437, "shock", ("head", "thumbs"), AMBER
            elif index == 1:
                who, cx, face, arms, accent = "nikki", 605, "doubt", ("shrug", "hip"), PINK
            else:
                who, cx, face, arms, accent = "golu", 535, "happy", ("thumbs", "hold"), MINT
            backlight(c, cx, 1300, 350, hexc(accent), .25)
            actor(c, who, cx, 1329, .95, t, self.mixer.mouth(who, t), face, arms, (.2, -.15))
        if cover:
            actor(c, "nikki", 757, 1351, .82, t, 0, "doubt", ("hold", "hip"), (-1, 0))

        vignette(c)
        if index == 3:
            backlight(c, 540, 1548, 490, hexc(MINT), .19)
        plate(c, 105, 1501, 870, 99, MINT, "#173349", 26)
        type_at(c, "SHOP", 204, 1550, 46, MINT, display=False)
        type_at(c, "cheappcgames.in.net", 608, 1550, 63, WHITE, display=False, max_width=610)
        if index == 1:
            text(c, "DELIVERY KA PROOF?", 1660, 59, PINK, max_width=800)
        if index == 3 or cover:
            text(c, "2,000+ CUSTOMERS", 1660, 52, AMBER, max_width=810)
        logo_badge(c, path=str(LOGO), cx=919, cy=177, r=52, glow=hexc(CYAN))
        return surface


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "out")
    parser.add_argument("--preview", action="store_true", help="Write a review frame for each beat.")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir) + os.sep
    required = [LOGO, PROOF, *(VOICE / f"{item[0]}.wav" for item in LINES),
                font_dir / "LuckiestGuy.ttf", font_dir / "Baloo2.ttf"]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("Missing render assets:\n  " + "\n  ".join(missing))

    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    reel = Reel014()
    reel.frame(0, cover=True).write_to_png(str(out / "reel014-cover.png"))
    if args.preview:
        for i, t in enumerate((0, *(start + .6 for start in reel.starts[1:])), 1):
            reel.frame(t).write_to_png(str(out / f"shot-{i:02d}.png"))
        return

    with TemporaryDirectory(prefix="reel014-", dir=out) as folder:
        wav = Path(folder) / "mix.wav"
        mp4 = Path(folder) / "reel014-steam-update.mp4"
        reel.mix(str(wav))
        encode(reel.frame, reel.mixer.NF, str(wav), str(mp4))
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(mp4),
                        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
        mp4.replace(out / mp4.name)


if __name__ == "__main__":
    main()
