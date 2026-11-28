"""Render Reel 014, a CPGS guide to two PC games and their plans."""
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
from draw import W, H, draw_character, ease_out, fill_stroke, gamepad, hexc, paint_text, rrect, text_surface
from reelkit import Mixer, backlight, build_timeline, caption, encode, logo_badge, vignette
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
    ("01", "golu", ["PC GAMERS!", "CAR CHASE,", "YA GHODE KI SAWAARI?"]),
    ("02", "nikki", ["STORY KHELOGE,", "YA DOSTON KE SAATH?"]),
    ("03", "raju", ["*RUK!*", "OFFLINE AUR ONLINE", "PLANS ALAG HAIN."]),
    ("04", "raju", ["*GTA V* AUR", "*RED DEAD REDEMPTION 2*.", "DONO KE PC OFFLINE PLANS", "*120 RUPEES* PER GAME."]),
    ("05", "nikki", ["SHEHAR MEIN MISSION", "AUR CAR CHASE CHAHIYE?", "PHIR *GTA V* DEKH."]),
    ("06", "golu", ["WILD WEST GHOOMNA HAI", "AUR KAHAANI KHELNI HAI?", "*RED DEAD 2* DEKH."]),
    ("07", "nikki", ["DOSTON SANG KHELNA HAI?", "*120 RUPEES* WALA PLAN", "*OFFLINE* HAI."]),
    ("08", "raju", ["MULTIPLAYER KE LIYE", "*ONLINE PLAN* DEKH.", "PC REQUIREMENTS AUR", "ACCESS KI SHARTEIN BHI PADH."]),
    ("09", "golu", ["THEEK HAI, PLAN SAMAJH GAYA.", "AB *DELIVERY KA PROOF*", "KAHAAN DEKHOON?"]),
    ("10", "raju", ["HUM *GST* AUR *UDYAM*", "REGISTERED HAIN.", "*2,000+ CUSTOMERS*!"]),
    ("11", "nikki", ["PURANE WHATSAPP ORDERS KE", "SCREENSHOTS SITE KE", "*DELIVERY PROOFS* MEIN HAIN."]),
    ("12", "golu", ["CHEAPPCGAMES.IN.NET KHOL.", "APNA GAME AUR SAHI PLAN CHUN."]),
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


def polygon(ctx, points, color):
    ctx.move_to(*points[0])
    for point in points[1:]:
        ctx.line_to(*point)
    ctx.close_path()
    ctx.set_source_rgb(*hexc(color))
    ctx.fill()


@lru_cache(maxsize=2)
def closing_art(city):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 416, 580)
    c = cairo.Context(surface)
    sky = cairo.LinearGradient(0, 0, 0, 580)
    colors = ("#122339", "#38657B", "#142135") if city else ("#271A37", "#CC734E", "#4B2C3A")
    for position, color in zip((0, .59, 1), colors):
        sky.add_color_stop_rgb(position, *hexc(color))
    c.set_source(sky)
    c.paint()
    dot(c, 268 if city else 215, 206, 76, "#FFA9BE" if city else "#FFCE76", .89)
    if city:
        for i in range(11):
            x = 6 + 39 * i
            height = 38 + (73 * i) % 134
            upper = 366 - height
            rounded(c, x, upper, 34, height + 23, 1, "#1B3048" if i % 3 else "#253C58")
            for row in range(1, height // 14):
                for col in range(2):
                    if (row * 3 + i + col) % 5 != 0:
                        dot(c, x + 9 + 14 * col, upper + row * 13, 1.5,
                            "#9AFFE6" if row % 3 else "#FF9EBA", .62)
        polygon(c, [(0, 399), (191, 363), (227, 363), (416, 399),
                    (416, 580), (0, 580)], "#192C42")
        path(c, [(198, 391), (143, 547)], "#25838F", 4)
        path(c, [(223, 390), (278, 547)], "#B65274", 4)
        polygon(c, [(70, 461), (82, 428), (132, 415), (164, 388), (259, 390),
                    (298, 421), (341, 433), (349, 462), (339, 479), (80, 479)], "#253549")
        polygon(c, [(148, 416), (174, 399), (251, 401), (276, 419)], "#6ED0D8")
        path(c, [(92, 445), (148, 442)], "#FFADC0", 6)
        path(c, [(279, 442), (328, 447)], "#FFADC0", 6)
        for x in (117, 307):
            dot(c, x, 479, 21, "#0E1729")
            dot(c, x, 479, 9, "#3D637A")
    else:
        polygon(c, [(0, 296), (71, 239), (102, 250), (129, 294), (183, 305),
                    (235, 261), (307, 286), (334, 317), (416, 277), (416, 580), (0, 580)], "#965348")
        polygon(c, [(0, 380), (85, 331), (130, 348), (186, 301), (231, 297),
                    (265, 334), (347, 346), (416, 308), (416, 580), (0, 580)], "#6C3B44")
        polygon(c, [(0, 449), (91, 389), (163, 416), (218, 365), (305, 389),
                    (416, 381), (416, 580), (0, 580)], "#4B2D3B")
        path(c, [(210, 405), (242, 432), (202, 470), (137, 518)], "#A76249", 8)
        for x, y, tall in ((69, 445, 101), (356, 463, 114)):
            path(c, [(x, y), (x, y - tall)], "#342739", 14)
            path(c, [(x - 24, y - tall + 25), (x - 24, y - 38), (x, y - 38)], "#342739", 10)
            path(c, [(x + 20, y - tall + 42), (x + 20, y - 52), (x, y - 52)], "#342739", 10)
    fade = cairo.LinearGradient(0, 355, 0, 573)
    fade.add_color_stop_rgba(0, .045, .052, .10, 0)
    fade.add_color_stop_rgba(1, .045, .052, .10, .94)
    c.set_source(fade)
    c.paint()
    return surface


def closing_poster(c, x, y, city, tilt, names=True):
    accent = CYAN if city else AMBER
    c.save()
    c.translate(x, y)
    c.rotate(tilt)
    plate(c, -208, -290, 416, 580, accent, "#172139", 28)
    c.save()
    rrect(c, -205, -287, 410, 574, 24)
    c.clip()
    c.set_source_surface(closing_art(city), -208, -290)
    c.paint()
    c.restore()
    type_at(c, "CITY ACTION" if city else "WILD WEST", 0, -214, 36, accent,
            display=False, max_width=360)
    if names:
        if city:
            type_at(c, "GTA V", 0, 204, 104, WHITE, max_width=359)
        else:
            type_at(c, "RED DEAD", 0, 172, 59, WHITE, max_width=359)
            type_at(c, "REDEMPTION 2", 0, 228, 48, WHITE, max_width=361)
    c.restore()


def closing_scene(c, t, u, mouth):
    field = cairo.LinearGradient(0, 0, 0, H)
    for phase, color in ((0, "#101421"), (.52, "#202137"), (1, "#0E1524")):
        field.add_color_stop_rgb(phase, *hexc(color))
    c.set_source(field)
    c.paint()
    backlight(c, 191, 770, 700, hexc("#2D9B98"), .30)
    backlight(c, 885, 803, 730, hexc("#DC7255"), .31)
    for i in range(9):
        x = (118 + 113 * i + 16 * math.sin(t * 2 + i)) % W
        y = 355 + (i * 141 - u * (81 + 9 * i)) % 1070
        dot(c, x, y, 2 + i % 3, CYAN if i % 2 else AMBER, .44)

    text(c, "CHEAP PC GAMES STORE", 255, 53, CYAN, max_width=823)
    text(c, "APNA GAME CHUNO", 363, 100, WHITE, max_width=930)
    drift = 1 - ease_out(u / .44)
    closing_poster(c, 310 - 54 * drift, 757 + 20 * drift, True, -.084 - .085 * drift)
    closing_poster(c, 770 + 55 * drift, 757 - 20 * drift, False, .084 + .085 * drift)

    backlight(c, 540, 784, 221, hexc(AMBER), .20)
    dot(c, 540, 790, 93, AMBER)
    c.save()
    c.arc(540, 790, 87, 0, math.tau)
    c.clip()
    dot(c, 540, 790, 89, "#26334D")
    actor(c, "golu", 540, 799, .49, t, mouth, "normal", ("down", "down"), (0, -.10))
    c.restore()

    text(c, "₹120", 1177, 166, AMBER, display=False,
         gain=.91 + .09 * ease_out(u / .37))
    text(c, "PER GAME  •  PC OFFLINE", 1281, 49, WHITE, display=False, max_width=760)

    backlight(c, 540, 1468, 440, hexc(MINT), .22)
    rounded(c, 103, 1424, 874, 129, 27, "#17354A")
    rounded(c, 103, 1411, 874, 129, 27, MINT)
    c.save()
    rrect(c, 103, 1411, 874, 129, 27)
    c.clip()
    x = 16 + 1100 * ease_out((u - .25) / .75)
    gleam = cairo.LinearGradient(x - 75, 0, x + 75, 0)
    gleam.add_color_stop_rgba(0, 1, 1, 1, 0)
    gleam.add_color_stop_rgba(.5, 1, 1, 1, .58)
    gleam.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(gleam)
    c.paint()
    c.restore()
    type_at(c, "cheappcgames.in.net", 503, 1474, 76, "#102D36", display=False, max_width=695)
    dot(c, 900, 1475, 39, "#1C464E")
    path(c, [(879, 1475), (919, 1475)], MINT, 6)
    path(c, [(903, 1458), (920, 1475), (903, 1492)], MINT, 6)
    logo_badge(c, path=str(LOGO), cx=919, cy=177, r=52, glow=hexc(AMBER))


def pill(c, label, x, y, width, accent, size=47):
    plate(c, x - width / 2, y - 42, width, 84, accent, "#182942", 20)
    type_at(c, label, x, y, size, WHITE, display=False, max_width=width - 30)


def game_world(c, city, t, u):
    art = closing_art(city)
    zoom = 1 + .075 * ease_out(u / 2.7)
    c.save()
    c.translate(540, 920)
    c.scale(3 * zoom, 3.46 * zoom)
    c.translate(-208 + 7 * math.sin(t * .8), -290)
    c.set_source_surface(art)
    c.paint()
    c.restore()
    if city:
        for j in range(8):
            x = (80 + j * 136 + 153 * u) % 1360 - 140
            y = 910 + j * 43
            c.set_source_rgba(*hexc(CYAN if j % 2 else PINK), .25)
            c.set_line_width(5)
            c.move_to(x, y)
            c.line_to(x + 94, y + 18)
            c.stroke()
    else:
        for j in range(18):
            x = (j * 171 + 44 * u) % W
            y = 700 + (j * 137) % 620 + 17 * math.sin(t * 3 + j)
            dot(c, x, y, 2 + j % 3, AMBER, .23)


def show_delivery(c, proof, u):
    plate(c, 102, 583, 876, 518, MINT, "#192B3E", 29)
    c.save()
    rrect(c, 114, 594, 852, 492, 18)
    c.clip()
    k = 1 + .02 * ease_out(u / 1.8)
    c.translate(112 - (k - 1) * 418, 597 - (k - 1) * 230)
    c.scale(855 * k / proof.get_width(), 488 * k / proof.get_height())
    c.set_source_surface(proof)
    c.paint()
    c.restore()


class Reel014:
    def __init__(self):
        gaps = {"01": .15, "02": .12, "03": .29, "04": .32, "08": .29, "11": .26}
        self.timeline = build_timeline(VOICE, LINES, gaps, lead=.055, default_gap=.22)
        self.starts = [line["start"] for line in self.timeline]
        self.end = max(46.35, self.timeline[-1]["end"] + 2.12)
        self.mixer = Mixer(self.timeline, self.end, ["golu", "nikki", "raju"])
        self.proof = cairo.ImageSurface.create_from_png(str(PROOF))

    def mix(self, path):
        cues = [(0, .02, sfx.boom, .37), (1, .06, sfx.pop, .28), (2, .05, sfx.stamp, .51),
                (3, .18, sfx.chaching, .44), (4, .16, sfx.whoosh, .39),
                (5, .12, sfx.whoosh, .32), (6, .12, sfx.error_buzz, .34),
                (7, .45, sfx.ding, .34), (8, .15, sfx.pop, .35),
                (9, .28, sfx.stamp, .41), (10, .26, sfx.sparkle, .35),
                (11, .14, sfx.sparkle, .43)]
        for i, delay, effect, gain in cues:
            self.mixer.add(effect(), self.starts[i] + delay, gain)
        self.mixer.render(path, bpm=123, music_gain=.22)

    def person(self, c, t, who, x, y, scale, face, arms, gaze=(0, 0), lean=0):
        actor(c, who, x, y, scale, t, self.mixer.mouth(who, t), face, arms, gaze, lean)

    def cover(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        c.set_source_surface(backdrop())
        c.paint()
        backlight(c, 301, 902, 570, hexc(CYAN), .29)
        backlight(c, 791, 891, 570, hexc(AMBER), .26)
        text(c, "PC GAMERS!", 350, 110, CYAN)
        text(c, "KAUNSI DUNIYA?", 470, 105, WHITE)
        closing_poster(c, 310, 872, True, -.10)
        closing_poster(c, 770, 872, False, .10)
        actor(c, "golu", 539, 1370, 1.18, 0, 0, "excited", ("thumbs", "hold"), (0, -1))
        vignette(c)
        logo_badge(c, path=str(LOGO), cx=919, cy=177, r=52, glow=hexc(CYAN))
        return surface

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        i = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[i])
        if i == 11:
            closing_scene(c, t, u, self.mixer.mouth("golu", t))
            return surface

        accent = (CYAN, PINK, AMBER, AMBER, CYAN, AMBER, PINK, MINT, PINK, MINT, CYAN)[i]
        if i in (4, 5):
            game_world(c, i == 4, t, u)
        else:
            c.set_source_surface(backdrop())
            c.paint()
            backlight(c, 540, 835, 690, hexc(accent), .15)
            for j in range(9):
                x = (132 + 172 * j + 25 * math.sin(t * .9 + j)) % W
                y = (437 + 163 * j - t * (20 + j % 3)) % H
                dot(c, x, y, 2 + j % 3, accent, .23 + .09 * math.sin(j + t * 3))

        reveal = ease_out(u / .45)
        c.save()
        if i not in (4, 5, 10):
            z = 1 + .028 * ease_out(u / 1.2)
            c.translate(540, 900)
            c.scale(z, z)
            c.translate(-540, -900)
        self.shot(c, i, t, u, reveal, accent)
        c.restore()
        vignette(c)
        caption(c, self.timeline, t, cy=1500, size=62)
        logo_badge(c, path=str(LOGO), cx=919, cy=177, r=52, glow=hexc(accent))
        return surface

    def shot(self, c, i, t, u, k, accent):
        person = self.person
        if i == 0:
            text(c, "PC GAMERS!", 343, 100, CYAN)
            text(c, "KAUNSI DUNIYA?", 452, 98, WHITE)
            closing_poster(c, 307 - 47 * (1 - k), 825, True, -.10, names=False)
            closing_poster(c, 773 + 47 * (1 - k), 825, False, .10, names=False)
            person(c, t, "golu", 542, 1227, 1.12, "excited", ("thumbs", "hold"), (0, -.7))
        elif i == 1:
            text(c, "STORY YA DOSTON KE SAATH?", 404, 78, PINK)
            pill(c, "STORY", 300 - 40 * (1 - k), 660, 366, AMBER, 57)
            pill(c, "MULTIPLAYER", 779 + 40 * (1 - k), 660, 366, CYAN, 53)
            gamepad(c, 547, 833, 1.04, rot=.09 * math.sin(t * 5), col="#303956")
            person(c, t, "golu", 230, 1139, .90, "confused", ("down", "head"), (1, .12))
            person(c, t, "nikki", 739, 1078, 1.37, "doubt", ("hip", "shrug"), (-1, 0), -.05)
        elif i == 2:
            for j in range(7):
                path(c, [(70 + j * 162, 1260), (775 + j * 162, 405)], "#465271", 3)
            text(c, "RUK!", 387, 168, AMBER, gain=.92 + .08 * k, tilt=-.065)
            text(c, "PEHLE PLAN DEKH", 528, 92, WHITE)
            pill(c, "OFFLINE", 291, 735, 360, MINT, 55)
            pill(c, "ONLINE", 789, 735, 360, CYAN, 55)
            type_at(c, "VS", 540, 735, 47, AMBER)
            person(c, t, "raju", 544, 1126, 1.31, "smirk", ("up", "thumbs"), (0, -.4))
        elif i == 3:
            text(c, "PC OFFLINE OFFER", 363, 84, CYAN)
            text(c, "₹120", 525, 205, AMBER, display=False, gain=.85 + .15 * k)
            text(c, "PER GAME", 634, 54, WHITE, display=False)
            listing(c, 724, True, True, t)
            listing(c, 984, False, True, t)
            person(c, t, "raju", 530, 1318, .65, "smirk", ("hold", "hold"))
        elif i in (4, 5):
            if i == 4:
                text(c, "GTA V", 411, 188, CYAN)
                pill(c, "CITY MISSIONS  •  CAR CHASES", 540, 564, 840, CYAN, 50)
                person(c, t, "nikki", 784, 1129, 1.12, "smirk", ("down", "hold"), (-1, -.4), -.05)
            else:
                text(c, "RED DEAD", 380, 113, AMBER)
                text(c, "REDEMPTION 2", 497, 114, WHITE)
                pill(c, "WILD WEST  •  STORY & EXPLORATION", 540, 631, 860, AMBER, 45)
                person(c, t, "golu", 303, 1118, 1.13, "excited", ("thumbs", "hold"), (1, -.3), .05)
        elif i == 6:
            text(c, "DOSTON KE SAATH?", 379, 103, PINK)
            text(c, "₹120", 641, 172, AMBER, display=False)
            pill(c, "PC OFFLINE PLAN", 540, 801, 760, AMBER, 57)
            person(c, t, "nikki", 543, 1140, 1.28, "doubt", ("shrug", "hip"), (0, -.5))
        elif i == 7:
            text(c, "ORDER SE PEHLE", 401, 94, MINT)
            rows = [("ONLINE OPTION + PRICE", CYAN), ("PC REQUIREMENTS", AMBER), ("ACTIVATION + ACCESS", PINK)]
            for j, (label, color) in enumerate(rows):
                e = ease_out((u - .48 * j) / .36)
                if e > 0:
                    pill(c, label, 540 - 67 * (1 - e), 637 + 162 * j, 797, color, 56)
            person(c, t, "raju", 829, 1286, .72, "smirk", ("up", "down"), (-1, -.7))
        elif i == 8:
            text(c, "DELIVERY KA", 425, 110, PINK)
            text(c, "PROOF?", 554, 155, WHITE, tilt=-.05)
            pill(c, "DELIVERY PROOFS", 747, 815, 469, MINT, 42)
            person(c, t, "golu", 366, 1110, 1.39, "confused", ("head", "shrug"), (1, -.2), .035)
        elif i == 9:
            text(c, "CHEAP PC GAMES STORE", 395, 82, WHITE)
            pill(c, "GST REGISTERED", 540, 627, 803, CYAN, 55)
            if u > .64:
                pill(c, "UDYAM REGISTERED", 540, 765, 803, MINT, 55)
            if u > 1.75:
                text(c, "2,000+ CUSTOMERS", 961, 84, AMBER)
            person(c, t, "raju", 539, 1220, .97, "smirk", ("thumbs", "hold"), (0, -.4))
        else:
            text(c, "DELIVERY PROOFS", 403, 102, CYAN)
            text(c, "PAST WHATSAPP ORDERS ON OUR SITE", 506, 44, WHITE, display=False)
            show_delivery(c, self.proof, u)
            pill(c, "cheappcgames.in.net", 540, 1180, 812, MINT, 58)
            person(c, t, "nikki", 814, 1343, .62, "normal", ("shrug", "hip"), (-1, -.7))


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
    reel.cover().write_to_png(str(out / "reel014-cover.png"))
    if args.preview:
        for i, line in enumerate(reel.timeline, 1):
            t = line["start"] + .60 * (line["end"] - line["start"])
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
