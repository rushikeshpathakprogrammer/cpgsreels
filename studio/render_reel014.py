"""Render the CPGS short '2 GB Update? Phir 40 GB Kyun?'."""
import argparse
from bisect import bisect_right
from functools import lru_cache
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cairo

import draw
from draw import (
    H, W, draw_character, ease_out, ease_out_back, fill_stroke, gamepad,
    hexc, paint_text, rrect, star, text_surface,
)
from reelkit import Mixer, backlight, build_timeline, caption, encode, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
LOGO = ROOT / "assets/logo.png"
VOICE = ROOT / "audio/reel014"
CYAN = "#67ECFF"
AMBER = "#FFCF69"
PINK = "#FF8DB3"
MINT = "#7CFFCA"
WHITE = "#F4F5FF"
INK = "#121829"
LINES = [
    ("01", "golu", ["*2 GB KA STEAM UPDATE!*", "BAS DO MINUTE."]),
    ("02", "nikki", ["TOH *40 GB* KYUN", "DIKH RAHA HAI, CHAMPION?"]),
    ("03", "raju", ["RUK! *2 GB DOWNLOAD* HAI.", "*40 GB DISK PE*", "PATCH HO RAHA HAI."]),
    ("04", "golu", ["MATLAB *WI-FI* KO", "BEKAAR MEIN GAALI DE RAHA THA?"]),
    ("05", "raju", ["HAAN! STEAM CHHOTI UPDATE SE BHI", "BADI GAME FILES", "*DOBAARA LIKH* SAKTA HAI."]),
    ("06", "nikki", ["*PARCEL* CHHOTA HAI.", "PAR ALMAARI POORI JAMAANI HAI."]),
    ("07", "raju", ["DOWNLOADS MEIN *DISK USAGE* DEKH.", "WOH CHAL RAHA HAI TOH", "PATCHING HO SAKTI HAI."]),
    ("08", "golu", ["*SPACE CHECK!*", "AB CHEAP PC GAMES STORE SE", "KYA KHELOON?"]),
    ("09", "raju", ["CITY ACTION KE LIYE *GTA V*", "YA WILD WEST KE LIYE", "*RED DEAD REDEMPTION 2*"]),
    ("10", "nikki", ["DONO KA *PC OFFLINE PLAN* HAI", "*120 RUPEES* KA.", "HAR GAME KA APNA PLAN."]),
    ("11", "raju", ["*CHEAPPCGAMES.IN.NET* KHOLO", "AUR APNA GAME CHUNO."]),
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


def arrow(c, x, y, size, color, angle=0):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    path(c, [(-size, 0), (size, 0)], color, max(6, size / 6))
    path(c, [(size * .35, -size * .61), (size, 0), (size * .35, size * .61)],
         color, max(6, size / 6))
    c.restore()


@lru_cache(maxsize=8)
def set_art(name, accent):
    """Fixed lighting, set geometry and depth for each location."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    base = cairo.LinearGradient(0, 0, 0, H)
    for offset, color in ((0, "#101323"), (.53, "#242C49"), (1, "#101525")):
        base.add_color_stop_rgb(offset, *hexc(color))
    c.set_source(base)
    c.paint()
    backlight(c, 385, 780, 910, hexc(accent), .32)
    backlight(c, 930, 1320, 760, (.43, .31, .72), .26)

    if name == "room":
        for x in (72, 1008):
            path(c, [(x, 0), (x, 1310)], "#333D5A", 3)
            path(c, [(x, 522), (x, 1050)], accent, 3)
        plate(c, 600, 548, 460, 651, "#536B8E", "#142640", 21)
        c.save()
        rrect(c, 611, 560, 438, 626, 15)
        c.clip()
        backlight(c, 927, 806, 333, hexc(accent), .39)
        dot(c, 923, 692, 46, "#BDCFFF", .64)
        for i in range(11):
            x = 594 + i * 47
            y = 836 + (67 * i) % 187
            rounded(c, x, y, 43, 400, 3, "#1B2A4A")
            for j in range(5):
                dot(c, x + 11 + 13 * (j % 2), y + 25 + j * 24, 2,
                    AMBER if j % 3 == 0 else CYAN, .72)
        path(c, [(827, 553), (827, 1192)], "#3D5272", 8)
        path(c, [(605, 896), (1050, 896)], "#3D5272", 8)
        c.restore()
        for row in range(2):
            y = 825 + 290 * row
            path(c, [(30, y), (295, y)], "#48547A", 10)
            for j in range(4):
                xx = 48 + j * 58
                hh = 74 + (j * 31) % 47
                rounded(c, xx, y - hh, 42, hh, 5, (accent, "#40607A", "#754D74", "#5B6B99")[j])
                path(c, [(xx + 11, y - 23), (xx + 30, y - 23)], "#E0ADA9", 2)

    elif name == "locker":
        for i in range(13):
            x = -160 + i * 126
            path(c, [(540 + (x - 540) * .36, 708), (x, H)], "#404976", 2)
            rounded(c, x, 430, 84, 548, 8, "#202944")
            path(c, [(x + 12, 507), (x + 66, 507)], accent, 2)
        for y in (735, 805, 942, 1130, 1405, 1810):
            path(c, [(0, y), (W, y)], "#404976", 2)

    else:
        for i in range(14):
            x = -100 + 95 * i
            dx = 110 if i % 2 else -110
            path(c, [(x, 0), (x, 475 + i * 29), (x + dx, 590 + i * 29),
                     (x + dx, 1750)], "#354760", 2)
            dot(c, x + dx, 590 + i * 29, 4, accent, .45)
        for j in range(20):
            x, y = (123 + j * 157) % W, 474 + (j * 129) % 1133
            dot(c, x, y, 2 + j % 3, accent, .42)
    return surf


def walls(c, name, accent, t):
    c.set_source_surface(set_art(name, accent))
    c.paint()
    for i in range(9):
        x = (87 + 199 * i + 23 * math.sin(t * .7 + i)) % W
        y = (i * 154 - t * (25 + i % 4)) % 1540
        dot(c, x, y, 2 + i % 3, accent, .19 + .1 * math.sin(i + t * 2))


def parcel(c, x, y, scale, t, color=AMBER):
    c.save()
    c.translate(x, y)
    c.rotate(.055 * math.sin(t * 3))
    c.scale(scale, scale)
    c.move_to(-82, -48)
    c.line_to(12, -96)
    c.line_to(107, -53)
    c.line_to(12, -3)
    c.close_path()
    fill_stroke(c, hexc(color), 4, hexc(INK))
    c.move_to(-82, -48)
    c.line_to(12, -3)
    c.line_to(12, 90)
    c.line_to(-82, 45)
    c.close_path()
    fill_stroke(c, hexc("#A26043"), 4, hexc(INK))
    c.move_to(12, -3)
    c.line_to(107, -53)
    c.line_to(107, 41)
    c.line_to(12, 90)
    c.close_path()
    fill_stroke(c, hexc("#DD9451"), 4, hexc(INK))
    path(c, [(-40, -67), (52, -24), (52, 3)], "#FFF19A", 13)
    path(c, [(-65, 10), (-11, 37)], "#EEC283", 5)
    path(c, [(-65, 23), (-23, 44)], "#EEC283", 5)
    c.restore()


def router(c, x, y, k, t, active):
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    for outer_x in (-107, 99):
        path(c, [(outer_x, -14), (outer_x + outer_x * .12, -137)], "#111421", 14)
        path(c, [(outer_x, -15), (outer_x + outer_x * .12, -125)], "#8197C2", 5)
    plate(c, -145, -23, 290, 108, "#7686BB", "#26344F", 24)
    path(c, [(-113, 7), (113, 7)], "#46537A", 3)
    for j in range(4):
        dot(c, -80 + 21 * j, 44, 6, MINT, .33 + .55 * ((int(t * 5) + j) % 4 != 0))
    if active:
        for j in range(3):
            c.arc(0, -31, 67 + 24 * j, math.pi * 1.20, math.pi * 1.80)
            c.set_source_rgba(*hexc(CYAN), .70 - j * .17)
            c.set_line_width(6)
            c.stroke()
    c.restore()


def readout(c, x, y, size_text, small_text, color, t, u, disk=False):
    plate(c, x - 206, y - 145, 412, 290, color)
    path(c, [(x - 164, y - 103), (x - 110, y - 103)], color, 5)
    for j in range(3):
        dot(c, x + 121 + 18 * j, y - 102, 4, color, .37 + j * .24)
    type_at(c, size_text, x, y - 17, 95, color, max_width=370)
    type_at(c, small_text, x, y + 75, 40, WHITE, display=False)
    width = 315 if not disk else 315 * (.31 + .64 * ease_out(u / 1.65))
    rounded(c, x - 157, y + 108, 315, 15, 7, "#2E425C")
    rounded(c, x - 157, y + 108, width, 15, 7, color)
    if disk:
        dot(c, x + 172, y + 70, 5, color, .53 + .40 * math.sin(t * 15))


def lab_drive(c, t, u):
    left, top = 147, 622
    plate(c, left, top, 786, 638, CYAN, "#101F37", 41)
    for x in (left + 34, left + 752):
        for y in (top + 35, top + 599):
            dot(c, x, y, 7, "#5C7D9C")
    for j in range(3):
        yy = 761 + j * 136
        path(c, [(195, yy), (885, yy)], "#2D6283", 5)
        arrow(c, 834, yy, 28, CYAN)
        for k in range(3):
            x = 254 + k * 183
            new = u > .29 + k * .26 + j * .15
            shade = "#295C72" if new else "#283C59"
            rounded(c, x - 61, yy - 56, 110, 105, 13, shade)
            for chip in range(3):
                rounded(c, x - 44, yy - 32 + chip * 19, 77, 8, 4,
                        (AMBER if chip == 1 else CYAN) if new else "#587192")
        dot(c, 196 + (u * (230 + j * 32)) % 640, yy, 9, AMBER)
    type_at(c, "SSD  /  WRITE", 540, 1194, 44, CYAN, display=False)


def cabinet(c, x, y, t, u):
    plate(c, x, y, 474, 559, PINK, "#30304E", 23)
    for j in range(3):
        yy = y + 72 + j * 155
        rounded(c, x + 27, yy, 418, 129, 12, "#1D233E")
        path(c, [(x + 29, yy + 119), (x + 444, yy + 119)], "#57618C", 5)
        for k in range(3):
            amt = ease_out((u - .16 * (j + k)) / .78)
            xx = x + 94 + 136 * k + (71 if k % 2 else -57) * (1 - amt)
            parcel(c, xx, yy + 64, .43 + .08 * ((j + k) % 2), t + k, (AMBER, PINK, MINT)[j])
    door = 395 * (1 - .86 * ease_out(u / .83))
    plate(c, x + 29, y + 40, door, 470, "#746398", "#353857", 13)
    path(c, [(x + door - 6, y + 237), (x + door - 6, y + 296)], PINK, 6)


def usage(c, u, t):
    plate(c, 115, 565, 850, 645, CYAN, "#111D32")
    type_at(c, "DOWNLOADS", 540, 652, 49, WHITE, display=False)
    for j, (label, color) in enumerate((("NETWORK", CYAN), ("DISK USAGE", AMBER))):
        yy = 763 + j * 226
        type_at(c, label, 540, yy - 18, 50, color, display=False)
        for k in range(3):
            path(c, [(182, yy + k * 39), (899, yy + k * 39)], "#344662", 2)
        wave = [(186 + i * 37, yy + 108 - (3 + (j * 37) * (
            1.13 + .51 * math.sin(i * 1.43 + t * 4) + .14 * math.sin(i * 3.7))))
                for i in range(20)]
        path(c, wave, color, 5)
        xpos, ypos = wave[min(19, int(u * 12))]
        dot(c, xpos, ypos, 9, color)
    if u > .55:
        dot(c, 855, 967, 14 + 3 * math.sin(t * 6), AMBER, .76)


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


def listing(c, y, city, u):
    accent = CYAN if city else AMBER
    k = ease_out(u / .47)
    if k <= .001:
        return
    x = 136 + (1 - k) * (-105 if city else 105)
    c.save()
    c.push_group()
    plate(c, x, y, 810, 268, accent, "#17243E")
    c.save()
    rrect(c, x + 3, y + 3, 804, 262, 24)
    c.clip()
    c.set_source_surface(product_art(city), x, y)
    c.paint()
    c.restore()
    type_at(c, "CITY ACTION" if city else "WILD WEST", x + 192, y + 53,
            34, accent, display=False)
    if city:
        type_at(c, "GTA V", x + 192, y + 138, 100, WHITE)
    else:
        type_at(c, "RED DEAD", x + 218, y + 111, 66, WHITE)
        type_at(c, "REDEMPTION 2", x + 218, y + 168, 55, WHITE)
    type_at(c, "WINDOWS PC", x + 192, y + 226, 33, accent, display=False)
    c.pop_group_to_source()
    c.paint_with_alpha(k)
    c.restore()


class Reel014:
    def __init__(self):
        self.timeline = build_timeline(VOICE, LINES, {
            "01": .10, "02": .10, "03": .23, "06": .20, "09": .17, "10": .16,
        }, lead=.07, default_gap=.18)
        self.starts = [item["start"] for item in self.timeline]
        self.end = self.timeline[-1]["end"] + 2.15
        self.mixer = Mixer(self.timeline, self.end, ["golu", "nikki", "raju"])

    def person(self, c, t, who, x, y, size, face, arms, gaze=(0, 0), lean=0):
        actor(c, who, x, y, size, t, self.mixer.mouth(who, t), face, arms, gaze, lean)

    def mix(self, output):
        cues = [(0, 0, sfx.boom, .51), (1, 0, sfx.stamp, .60), (2, .035, sfx.whoosh, .36),
                (3, .14, sfx.boing, .32), (4, .25, sfx.ticks, .26), (5, .27, sfx.pop, .41),
                (6, .50, sfx.ding, .34), (7, .34, sfx.pop, .38), (8, .10, sfx.whoosh, .35),
                (9, .45, sfx.chaching, .42), (10, .10, sfx.sparkle, .43)]
        for i, delay, make, gain in cues:
            self.mixer.add(make(), self.starts[i] + delay, gain)
        theme = sfx.synthwave_track(self.end + 1, bpm=119, seed=14)
        self.mixer.render(output, bpm=119, music_gain=.25, music=theme)

    def shot(self, c, i, t, u):
        pop = .84 + .16 * ease_out_back(u / .3)
        n = self.person
        if i == 0:
            text(c, "STEAM UPDATE", 377, 80, CYAN)
            text(c, "SIRF 2 GB?!", 506, 153, WHITE, gain=pop, tilt=-.035)
            readout(c, 731, 801, "2 GB", "DOWNLOAD", CYAN, t, u)
            n(c, t, "golu", 310, 1140, 1.57, "excited", ("thumbs", "pad"), (1, -1), .055)
            gamepad(c, 477, 1366, .66, rot=-.13 + .04 * math.sin(t * 7), col="#2D4564")
        elif i == 1:
            text(c, "PHIR 40 GB?", 449, 139, AMBER, gain=pop, tilt=.052)
            readout(c, 352, 784, "40 GB", "DISK ACTIVITY", AMBER, t, u, True)
            n(c, t, "golu", 261, 1249, 1.02, "shock", ("head", "down"), (1, -.3))
            n(c, t, "nikki", 738 - 47 * (1 - ease_out(u / .42)), 1011, 1.49,
              "doubt", ("shrug", "hip"), (-1, -.25), -.09)
        elif i == 2:
            text(c, "DOWNLOAD  VS  PATCH", 405, 85, WHITE, gain=pop)
            readout(c, 295, 783, "2 GB", "DOWNLOAD", CYAN, t, u)
            readout(c, 785, 783, "40 GB", "DISK ACTIVITY", AMBER, t, u, True)
            n(c, t, "raju", 549, 1214, 1.33, "smirk", ("up", "up"), (0, -.3), .015)
        elif i == 3:
            text(c, "WI-FI BEGUNAAH?", 436, 90, CYAN, gain=pop, tilt=-.04)
            router(c, 741, 879, 1.27, t, True)
            n(c, t, "golu", 363, 1120, 1.64, "confused", ("head", "shrug"), (1, -.2), .045)
            for j in range(3):
                type_at(c, "?", 696 + 85 * j, 700 - 43 * math.sin(t * 5 + j), 66, AMBER, tilt=.12 * j)
        elif i == 4:
            text(c, "CHHOTI UPDATE", 367, 84, CYAN)
            text(c, "BADI FILE REWRITE", 475, 94, AMBER, gain=pop)
            lab_drive(c, t, u)
            n(c, t, "raju", 855, 1320, .79, "smirk", ("up", "down"), (-1, -.8))
        elif i == 5:
            text(c, "PARCEL CHHOTA HAI", 436, 91, PINK, gain=pop)
            cabinet(c, 422, 648, t, u)
            n(c, t, "nikki", 262, 1120, 1.23, "smirk", ("hip", "hold"), (1, -.3), .08)
            parcel(c, 465 + 31 * ease_out(u / .5), 1239 - 92 * ease_out(u / .85), .77, t)
        elif i == 6:
            text(c, "DISK USAGE DEKH", 435, 104, AMBER, gain=pop)
            usage(c, u, t)
            n(c, t, "raju", 837, 1302, .93, "smirk", ("up", "down"), (-1, -.9))
        elif i == 7:
            text(c, "SPACE CHECK!", 384, 106, MINT)
            text(c, "AB KYA KHELOON?", 496, 103, WHITE, gain=pop)
            backlight(c, 741, 845, 365, hexc(MINT), .42)
            gamepad(c, 742, 853 - 46 * ease_out(u / .6), 1.65,
                    rot=-.16 + .054 * math.sin(t * 4), col="#345B70")
            n(c, t, "golu", 345, 1100, 1.46, "excited", ("thumbs", "hold"), (1, -1), .05)
        elif i == 8:
            text(c, "APNA NEXT GAME CHUNO", 409, 79, CYAN, gain=pop)
            listing(c, 532, True, u + .08)
            listing(c, 839, False, u - 1.52)
            n(c, t, "raju", 805, 1277, .83, "smirk", ("up", "down"), (-1, -.8))
        elif i == 9:
            text(c, "PC OFFLINE PLANS", 417, 94, PINK, gain=pop)
            plate(c, 114, 565, 852, 520, AMBER, "#212039", 38)
            backlight(c, 540, 795, 393, hexc(AMBER), .32)
            text(c, "GTA V  /  RDR2", 670, 92, WHITE)
            type_at(c, "₹120", 540, 829, 197, AMBER, display=False, gain=pop)
            text(c, "PER GAME  •  PC OFFLINE", 1010, 53, WHITE, display=False)
            n(c, t, "nikki", 350, 1245, .97, "smirk", ("hip", "point"), (1, -.5))
        else:
            text(c, "CHEAP PC GAMES STORE", 393, 78, CYAN)
            text(c, "SHOP PC GAMES", 512, 110, AMBER, gain=pop, tilt=-.037)
            plate(c, 101, 638, 878, 139, MINT, "#183247", 32)
            type_at(c, "cheappcgames.in.net", 540, 706, 78, WHITE, display=False, max_width=797)
            type_at(c, "GTA V   /   RED DEAD REDEMPTION 2", 540, 843, 46, MINT, display=False, max_width=840)
            p = ease_out(u / .5)
            for j, (x, y) in enumerate(((134, 931), (930, 902), (628, 940), (431, 904))):
                star(c, x, y + math.sin(t * 4 + j) * 11, 14 * p, n=4, inner=.37)
                c.set_source_rgba(*hexc(AMBER), .72)
                c.fill()
            n(c, t, "golu", 199, 1260, .99, "happy", ("cheer", "down"), (1, -1), .04)
            n(c, t, "nikki", 884, 1251, .98, "smirk", ("down", "thumbs"), (-1, 0), -.03)
            n(c, t, "raju", 545, 1119, 1.28, "smirk", ("hold", "hip"), (0, -1), -.03)

    def frame(self, t):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        i = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[i])
        location = ("room", "room", "circuit", "room", "circuit", "locker", "circuit",
                    "room", "circuit", "circuit", "circuit")[i]
        accent = (CYAN, PINK, CYAN, PINK, CYAN, PINK, AMBER, MINT, CYAN, PINK, MINT)[i]
        walls(c, location, accent, t)
        c.save()
        zoom = 1 + (.052 if i in (0, 1, 3, 5, 8) else .026) * ease_out(u / 1.6)
        focus = (420, 720, 540, 510, 555, 610, 505, 530, 490, 540, 540)[i]
        c.translate(focus + 11 * math.sin(u * 2.1), 850)
        c.scale(zoom, zoom)
        c.translate(-focus, -850)
        self.shot(c, i, t, u)
        c.restore()

        if i in (2, 4, 6, 8) and u < .14:
            cut = (1 - ease_out(u / .14)) * 920
            c.move_to(0, 0)
            c.line_to(cut, 0)
            c.line_to(cut - 347, H)
            c.line_to(0, H)
            c.close_path()
            c.set_source_rgba(*hexc(accent), .76)
            c.fill()
        vignette(c)
        shade = cairo.LinearGradient(0, 1340, 0, 1920)
        shade.add_color_stop_rgba(0, .025, .04, .08, 0)
        shade.add_color_stop_rgba(.42, .025, .04, .08, .53)
        shade.add_color_stop_rgba(1, .025, .04, .08, .86)
        c.rectangle(0, 1340, W, 580)
        c.set_source(shade)
        c.fill()
        caption(c, self.timeline, t, cy=1491, size=64)
        logo_badge(c, path=str(LOGO), cx=914, cy=201, r=58, glow=hexc(CYAN))
        return surf

    def cover(self):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        walls(c, "circuit", CYAN, .6)
        backlight(c, 664, 954, 558, hexc(AMBER), .38)
        text(c, "STEAM UPDATE", 330, 68, CYAN)
        text(c, "2 GB VS", 522, 129, WHITE, tilt=-.04)
        text(c, "40 GB?!", 701, 196, AMBER, tilt=-.037)
        arrow(c, 753, 915, 75, CYAN, .67)
        parcel(c, 823, 1055, 1.12, .1)
        n = self.person
        n(c, 0, "golu", 363, 1170, 1.64, "shock", ("head", "head"), (1, 0), .04)
        n(c, 0, "nikki", 767, 1395, 1.05, "doubt", ("shrug", "hip"), (-1, -1), -.05)
        plate(c, 124, 1582, 832, 115, MINT, "#183347", 28)
        text(c, "PC PICKS  /  GTA V & RDR2", 1640, 56, WHITE, display=False, max_width=765)
        vignette(c)
        logo_badge(c, path=str(LOGO), cx=914, cy=201, r=58, glow=hexc(CYAN))
        return surf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "out")
    parser.add_argument("--preview", action="store_true", help="Write the cover and per-shot review frames.")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir) + os.sep
    required = [LOGO, *(VOICE / f"{item[0]}.wav" for item in LINES),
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
            start, end = line["start"], line["end"]
            reel.frame(start + (end - start) * .60).write_to_png(str(out / f"shot-{i:02d}.png"))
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
