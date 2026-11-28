"""Reel 013: Golu takes his gaming budget back to the arcade."""
import argparse
from bisect import bisect_right
from functools import lru_cache, partial
from io import BytesIO
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import cairo
from PIL import Image

from draw import (
    FONTS, H, W, coin, draw_character, draw_monitor, draw_wallet, ease_out,
    ease_out_back, ellipse, fill_stroke, gamepad, hexc, icon_key, icon_platform,
    icon_sysreq, money_note, paint_text, rrect, star, text_surface,
)
from reelkit import Mixer, backlight, build_timeline, caption, encode, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT = ROOT / "shots/site003/home_hi.png"
LOGO = ROOT / "assets/logo.png"
LINES = [
    ("01", "golu", ["BHAI! GAMING BUDGET", "SIRF *500 RUPEES!*"]),
    ("02", "nikki", ["TOH? GAMING", "RETIREMENT LE RAHA HAI KYA?"]),
    ("03", "raju", ["PROBLEM TERA BUDGET NAHI", "GAME KHAREEDNE KA", "*TAREEKA* HAI!"]),
    ("04", "golu", ["*MATLAB?!*"]),
    ("05", "raju", ["CHEAP PC GAMES STORE KHOL", "AUR APNE BUDGET MEIN", "*PC GAMES* DEKH!"]),
    ("06", "golu", ["AREY! MAIN TOH EK GAME KE LIYE", "PAISA JOD RAHA THA!"]),
    ("07", "nikki", ["PEHLE *PC REQUIREMENTS* CHECK KAR", "PHIR BUDGET KE HISAAB SE", "GAME CHOOSE KAR!"]),
    ("08", "raju", ["VISIT KARO", "CHEAPPCGAMES.IN.NET", "AUR GAME KI", "*COMPLETE DETAILS* CHECK KARO!"]),
    ("09", "golu", ["BUDGET CHHOTA", "*GAMING BADI!*"]),
]
VOICE_DIR = ROOT / "audio/reel013"
VIOLET = "#A18BFF"
MINT = "#65F2D2"
PINK = "#FF83B1"
AMBER = "#FFD36C"
CAPTION_Y = 1450


def rgb(hex_color):
    return tuple(bytes.fromhex(hex_color.lstrip("#")))


def rect(ctx, x, y, width, height, color, radius=0):
    if radius:
        rrect(ctx, x, y, width, height, radius)
    else:
        ctx.rectangle(x, y, width, height)
    ctx.set_source_rgb(*hexc(color))
    ctx.fill()


def edge(ctx, points, color, width=2):
    ctx.move_to(*points[0])
    for point in points[1:]:
        ctx.line_to(*point)
    ctx.set_source_rgb(*hexc(color))
    ctx.set_line_width(width)
    ctx.stroke()


def field(ctx, color, low, x, y):
    gradient = cairo.LinearGradient(0, 0, 0, H)
    gradient.add_color_stop_rgb(0, *hexc("#0B1020"))
    gradient.add_color_stop_rgb(0.62, *hexc(low))
    gradient.add_color_stop_rgb(1, *hexc("#101321"))
    ctx.set_source(gradient)
    ctx.paint()
    backlight(ctx, x, y, 850, hexc(color), .32)


def title(ctx, text, y, size, color, max_width=900, k=1, angle=0, x=540):
    style = dict(fill=rgb(color), stroke=(13, 15, 32), sw=max(3, size // 14),
                 font="LuckiestGuy.ttf")
    _, width, _, _ = text_surface(text, size, **style)
    paint_text(ctx, text, x, y + (1 - k) * 22, size,
               scale=min(k, max_width / width), rot=angle, **style)


def label(ctx, text, x, y, size, color="#E1E7FF"):
    paint_text(ctx, text, x, y, size, font="Baloo2.ttf", fill=rgb(color), sw=0, pad=5)


def frame_panel(ctx, x, y, width, height, accent, fill="#151D32", radius=26):
    rect(ctx, x + 9, y + 14, width, height, "#080F1A", radius)
    rrect(ctx, x, y, width, height, radius)
    fill_stroke(ctx, hexc(fill), 4, hexc(accent))


def sit(ctx, mixer, who, t, x, y, scale, expression, arms, gaze=(0, 0), lean=0):
    ctx.save()
    ctx.translate(x, y + 6 * math.sin(t * 4 + x))
    ctx.rotate(lean)
    draw_character(ctx, who, 0, 0, scale, mouth=mixer.mouth(who, t),
                   expr=expression, t=t, arm=arms, look=gaze,
                   blink=(t + x / 138) % 3.15 < .11)
    ctx.restore()


@lru_cache(maxsize=1)
def wallpaper():
    """The layered arcade set is common to the conversation shots."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    field(ctx, "#5744D1", "#20244D", 395, 790)
    for x in range(-95, W, 140):
        rect(ctx, x, 555, 2, 840, "#313B65")
    for y in range(580, 1340, 92):
        rect(ctx, 0, y, W, 2, "#313B65")
    frame_panel(ctx, 610, 380, 470, 480, "#46466E", "#101F3B")
    ctx.save()
    rrect(ctx, 634, 402, 425, 435, 15)
    ctx.clip()
    field(ctx, "#B66FAD", "#263D79", 884, 530)
    ctx.set_source_rgba(.82, .83, 1, .8)
    ctx.arc(910, 519, 46, 0, math.tau)
    ctx.fill()
    for j in range(11):
        x = 632 + j * 42
        y = 625 + (j * 47) % 142
        rect(ctx, x, y, 39, 270, "#14233F")
        for row in range(5):
            if (j + row) % 3:
                rect(ctx, x + 11, y + 16 + 24 * row, 6, 9, "#746A9A")
                rect(ctx, x + 23, y + 16 + 24 * row, 6, 9, "#F3AE91")
    rect(ctx, 826, 392, 10, 460, "#3B4264")
    rect(ctx, 622, 658, 450, 9, "#3B4264")
    ctx.restore()
    frame_panel(ctx, 53, 530, 216, 286, "#7568BE", "#20284C", 15)
    for j, color in enumerate([MINT, VIOLET, AMBER, PINK]):
        x = 76 + j * 43
        rect(ctx, x, 570 + 25 * (j % 2), 34, 115 - 25 * (j % 2), color, 6)
        rect(ctx, x + 7, 613, 20, 6, "#222741", 2)
    rect(ctx, 65, 686, 190, 9, "#74659D", 3)
    gamepad(ctx, 161, 744, .37, col="#594C92")
    rect(ctx, 0, 1170, W, 4, "#535683")
    return surface


def arcade(ctx, t, light):
    ctx.set_source_surface(wallpaper())
    ctx.paint()
    backlight(ctx, 275, 710, 420, hexc(light), .29)
    backlight(ctx, 975, 1020, 560, hexc(VIOLET), .22)
    for j in range(14):
        x = (83 + j * 127 + math.sin(t / 3 + j) * 34) % W
        y = (310 + j * 89 - t * (12 + j % 3)) % 1250
        ctx.set_source_rgba(.75, .74, 1, .12 + .06 * math.sin(t + j))
        ctx.arc(x, y, 2 + j % 3, 0, math.tau)
        ctx.fill()


def counter(ctx, y=1220, accent=VIOLET):
    ctx.move_to(-60, y + 107)
    ctx.line_to(50, y)
    ctx.line_to(1030, y)
    ctx.line_to(1140, y + 107)
    ctx.line_to(1140, H)
    ctx.line_to(-60, H)
    ctx.close_path()
    gradient = cairo.LinearGradient(0, y, 0, H)
    gradient.add_color_stop_rgb(0, *hexc("#414B70"))
    gradient.add_color_stop_rgb(.15, *hexc("#252E50"))
    gradient.add_color_stop_rgb(1, *hexc("#111628"))
    ctx.set_source(gradient)
    ctx.fill()
    edge(ctx, [(0, y + 95), (W, y + 95)], accent, 5)
    edge(ctx, [(0, y + 110), (W, y + 110)], "#0C1226", 12)
    for x in (74, 858):
        frame_panel(ctx, x, y + 330, 148, 94, "#252B43", "#12192A", 10)
        for j in range(6):
            edge(ctx, [(x + 18, y + 348 + j * 12), (x + 130, y + 348 + j * 12)],
                 "#202C44", 4)
    backlight(ctx, 540, y + 120, 475, hexc(accent), .07)
    for x in (60, 100, 980, 1020):
        ctx.arc(x, y + 54, 4, 0, math.tau)
        ctx.set_source_rgb(*hexc(accent))
        ctx.fill()


def game_screen(ctx, x, y, width, height, t):
    ctx.save()
    ctx.rectangle(x, y, width, height)
    ctx.clip()
    ctx.translate(x, y)
    ctx.scale(width / 360, height / 215)
    rect(ctx, 0, 0, 360, 215, "#141635")
    backlight(ctx, 180, 72, 165, hexc(VIOLET), .6)
    rect(ctx, 0, 158, 360, 57, "#222858")
    for j in range(6):
        edge(ctx, [(j * 70 - 16, 215), (180 + (j - 2.5) * 30, 158)], "#65548C")
        edge(ctx, [(0, 160 + j * j * 2), (360, 160 + j * j * 2)], "#65548C")
    for j in range(16):
        x = (j * 64 - t * 36) % 430 - 35
        y = 107 + (j * 5) % 52
        rect(ctx, x, y, 27, 58, ("#6964B5", "#42377D")[j % 2])
        rect(ctx, x + 5, y + 12, 5, 5, "#EAC9D8")
    for j in range(3):
        coin(ctx, 155 + j * 62, 113 - j * 12, 14, t + .2 * j)
    ctx.restore()


def stamp(ctx, text, x, y, width, pulse, accent):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(-.09)
    ctx.scale(pulse, pulse)
    frame_panel(ctx, -width / 2, -55, width, 110, accent, "#241833", 14)
    title(ctx, text, 1, 66, accent, max_width=width - 36, x=0)
    ctx.restore()


def cartridge(ctx, x, y, scale, kind, accent):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    frame_panel(ctx, -118, -137, 236, 274, accent, "#151B32", 20)
    rect(ctx, -93, -110, 186, 156, "#272C4E", 11)
    backlight(ctx, 0, -38, 111, hexc(accent), .44)
    if kind == "race":
        for j in range(3):
            edge(ctx, [(-68, 19 - j * 18), (0, -63 - j * 6), (68, 19 - j * 18)], accent, 7)
    elif kind == "quest":
        star(ctx, 0, -31, 57, n=4, inner=.35)
        ctx.set_source_rgb(*hexc(accent))
        ctx.fill()
    else:
        for j in range(3):
            ctx.arc(0, -28, 20 + j * 13, .2 + j, math.tau - .4 + j)
            ctx.set_line_width(5)
            ctx.set_source_rgb(*hexc(accent))
            ctx.stroke()
    label(ctx, {"race": "RACING", "quest": "ADVENTURE", "arcade": "ARCADE"}[kind],
          0, 83, 27)
    ctx.restore()


def inspection(ctx, amount, beat):
    for j, (text, icon, accent) in enumerate((
        ("PC REQUIREMENTS", icon_sysreq, MINT),
        ("PLATFORM / EDITION", icon_platform, VIOLET),
        ("ACCESS TERMS", icon_key, AMBER),
    )):
        enter = ease_out((amount - .19 * j) / .25)
        x = 418 - 80 * (1 - enter)
        y = 655 + j * 142
        ctx.save()
        ctx.push_group()
        frame_panel(ctx, x - 298, y - 54, 596, 108, accent, "#25213D", 18)
        backlight(ctx, x - 224, y, 45, hexc(accent), .25)
        icon(ctx, x - 224, y, .81)
        label(ctx, text, x + 23, y + 1, 39)
        if amount > .19 * j + .21:
            edge(ctx, [(x + 230, y), (x + 240, y + 10), (x + 258, y - 12)], accent, 5)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(enter)
        ctx.restore()
    line_y = 595 + 450 * min(1, beat)
    edge(ctx, [(123, line_y), (705, line_y)], "#744B83", 2)


def store_header():
    # Keep the authentic navigation and search field clear of archived offers.
    with Image.open(SCREENSHOT) as source:
        header = source.crop((0, 128, 1290, 495)).resize((774, 220), Image.Resampling.LANCZOS)
    buf = BytesIO()
    header.save(buf, format="PNG")
    buf.seek(0)
    return cairo.ImageSurface.create_from_png(buf)


def browser_prop(ctx, header, t, u):
    left = 119 + 32 * (1 - ease_out(u / .45))
    y = 563
    frame_panel(ctx, left, y, 838, 565, MINT, "#131D2E", 27)
    for j, color in enumerate((PINK, AMBER, MINT)):
        ctx.arc(left + 38 + j * 22, y + 32, 5, 0, math.tau)
        ctx.set_source_rgb(*hexc(color))
        ctx.fill()
    rect(ctx, left + 132, y + 14, 566, 38, "#222F44", 17)
    label(ctx, "cheappcgames.in.net", left + 415, y + 32, 28)
    ctx.set_source_surface(header, left + 31, y + 70)
    ctx.paint()
    k = ease_out((u - .25) / .65)
    for i, (word, accent) in enumerate((("Requirements", MINT), ("Edition", VIOLET), ("Access terms", AMBER))):
        xx = left + 38 + 253 * i
        yy = y + 390 + (1 - k) * 46
        frame_panel(ctx, xx, yy, 239, 94, accent, "#1E2B40", 12)
        label(ctx, word, xx + 119, yy + 47, 29)
    px = left + 558 + 174 * ease_out(u / 1.2)
    py = y + 317 + 59 * ease_out((u - .5) / .7)
    backlight(ctx, px, py, 55 + 16 * math.sin(t * 5), hexc(MINT), .63)
    edge(ctx, [(px, py + 23), (px, py), (px + 19, py + 13), (px + 8, py + 13),
               (px + 14, py + 25)], "#F4FDFF", 4)


def track_particles(ctx, t, amount, accent):
    for j in range(16):
        angle = j * 2.4 + t * .2
        distance = (90 + j * 29) * (.35 + amount)
        x = 540 + distance * math.cos(angle)
        y = 880 + distance * math.sin(angle)
        star(ctx, x, y, 4 + j % 4 * 2, 4, inner=.4)
        ctx.set_source_rgba(*hexc(accent), .36 + .15 * math.sin(j + t * 3))
        ctx.fill()


class Reel013:
    def __init__(self):
        self.timeline = build_timeline(VOICE_DIR, LINES, {"02": .28, "04": .24, "07": .31},
                                       lead=.16, default_gap=.22)
        self.starts = [line["start"] for line in self.timeline]
        self.endcard = self.timeline[-1]["end"] + .35
        self.mixer = Mixer(self.timeline, self.endcard + 3.05, ["golu", "raju", "nikki"])
        self.header = store_header()

    def mix(self, path):
        cues = [
            (0, .01, sfx.boom, .64), (0, .48, sfx.pop, .48),
            (1, .24, sfx.sad_trombone, .32), (2, 0, sfx.stamp, .57),
            (3, .05, sfx.boing, .35), (4, .12, sfx.whoosh, .43),
            (5, .42, sfx.chaching, .41), (6, .55, sfx.ding, .44),
            (7, .17, sfx.pop, .52), (8, .14, sfx.sparkle, .49),
        ]
        for index, delay, make_sound, gain in cues:
            self.mixer.add(make_sound(), self.starts[index] + delay, gain)
        self.mixer.add(sfx.boom(), self.endcard, .39)
        theme = sfx.synthwave_track(self.mixer.end + 1, bpm=118, seed=13)
        self.mixer.render(path, music_gain=.28, music=theme)

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surface)
        i = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[i])
        if t >= self.endcard:
            self.finish(ctx, t, t - self.endcard)
        else:
            self.shot(ctx, t, i, u)
        vignette(ctx)
        if t < self.endcard:
            caption(ctx, self.timeline, t, cy=CAPTION_Y, size=64)
        logo_badge(ctx, t, path=str(LOGO), cx=922, cy=216, r=59, glow=hexc(VIOLET))
        return surface

    def shot(self, ctx, t, i, u):
        mixer = self.mixer
        pop = .78 + .22 * ease_out_back(u / .33)
        if i in (0, 1, 3, 5):
            arcade(ctx, t, (AMBER, PINK, AMBER, MINT)[(0, 1, 3, 5).index(i)])
        elif i in (2, 4, 6, 7, 8):
            accent = {2: MINT, 4: MINT, 6: PINK, 7: VIOLET, 8: AMBER}[i]
            field(ctx, accent, "#252043" if i in (6, 7) else "#1D3042", 590, 810)
            track_particles(ctx, t, ease_out(u / 1.2), accent)

        ctx.save()
        zoom = 1 + (0.07 if i in (0, 2, 3, 6, 8) else .038) * ease_out(u / 1.6)
        focus_x = (410, 650, 640, 540, 510, 405, 675, 545, 540)[i]
        ctx.translate(focus_x - 23 * math.sin(min(u, 1.5)), 890)
        ctx.scale(zoom, zoom)
        ctx.translate(-focus_x, -890)

        if i == 0:
            draw_monitor(ctx, 766, 704, 485, 325, t, partial(game_screen, t=t))
            sit(ctx, mixer, "golu", t, 315, 872, 1.37, "shock", ("head", "hold"), (1, .2), -.07)
            counter(ctx)
            draw_wallet(ctx, 727, 1155, .98, open_amt=.9, t=t)
            money_note(ctx, 722, 1017 - 77 * ease_out(u / .65), 1.03,
                       rot=-.20 + .07 * math.sin(t * 4), t=t, amount="₹500")
            title(ctx, "GAMING BUDGET", 379, 90, "#F5EEFF")
            title(ctx, "SIRF 500?!", 493, 136, AMBER, k=pop, angle=-.05)
        elif i == 1:
            sit(ctx, mixer, "golu", t, 268, 1005, .98, "sad", ("shrug", "down"), (1, -.1), .08)
            sit(ctx, mixer, "nikki", t, 759, 902, 1.22, "smirk", ("shrug", "hip"), (-1, 0), -.10)
            counter(ctx)
            gamepad(ctx, 577, 1255, .56, rot=.08, col="#58447E")
            title(ctx, "GAMING", 381, 78, "#F5EEFF")
            stamp(ctx, "RETIREMENT?", 545, 512, 638, pop, PINK)
        elif i == 2:
            for j in range(8):
                edge(ctx, [(-120, 1040 + j * 85), (1190, 450 + j * 85)], "#334E64", 2)
            title(ctx, "BUDGET THEEK HAI", 397, 82, "#E4FFF7")
            title(ctx, "TAREEKA BADAL!", 510, 98, MINT, k=pop, angle=-.04)
            sit(ctx, mixer, "golu", t, 213, 1040, .88, "confused", ("down", "shrug"), (1, 0))
            sit(ctx, mixer, "raju", t, 686 - 44 * (1 - ease_out(u / .35)), 892,
                1.29, "smirk", ("shrug", "thumbs"), (-1, 0), -.08)
            counter(ctx, accent=MINT)
            gamepad(ctx, 551, 1265, .64, rot=-.06, col="#21615D")
        elif i == 3:
            backlight(ctx, 540, 850, 583, hexc(AMBER), .38)
            for j, x in enumerate((281, 812)):
                title(ctx, "?", 677 + 32 * math.sin(t * 8 + j), 140, AMBER, x=x, angle=.17 * (2*j-1))
            sit(ctx, mixer, "golu", t, 540, 936, 1.62, "confused", ("head", "head"), lean=.05)
            title(ctx, "MATLAB?!", 449, 142, "#FFF4D9", k=pop, angle=-.06)
        elif i == 4:
            title(ctx, "APNE BUDGET MEIN", 389, 77, "#E4FFF7")
            title(ctx, "PC GAMES", 499, 120, MINT, k=pop)
            for j, (kind, accent) in enumerate((("race", PINK), ("quest", AMBER), ("arcade", MINT))):
                k = .20 + .80 * ease_out_back((u - .13 * j) / .55)
                cartridge(ctx, 242 + j * 294, 790 + 30 * math.sin(t * 2.3 + j) + 85 * (1-k), k, kind, accent)
            sit(ctx, mixer, "golu", t, 224, 1160, .8, "excited", ("up", "hold"), (1, -1))
            sit(ctx, mixer, "raju", t, 773, 1096, .97, "smirk", ("shrug", "up"), (-1, -.6))
            counter(ctx, y=1328, accent=MINT)
        elif i == 5:
            title(ctx, "PAISA JOD RAHA THA!", 429, 79, AMBER, k=pop)
            sit(ctx, mixer, "golu", t, 363, 891, 1.26, "doubt" if u < .5 else "excited",
                ("head", "hold"), (1, .2), .05)
            sit(ctx, mixer, "raju", t, 855, 1030, .75, "smirk", ("down", "hip"), (-1, 0))
            counter(ctx)
            draw_wallet(ctx, 740, 1172, .86, open_amt=.8, happy=True, t=t)
            for j in range(3):
                k = ease_out((u - j * .12) / .55)
                coin(ctx, 739 - 83 * k * (j - 1), 1112 - 254 * k + 60 * k * k, 28, t + j)
        elif i == 6:
            title(ctx, "PEHLE CHECK KAR!", 418, 91, PINK, k=pop)
            inspection(ctx, u, u / 2.15)
            sit(ctx, mixer, "nikki", t, 791, 1130, .96, "doubt", ("point", "hip"), (-1, -.4), -.11)
            counter(ctx, y=1300, accent=PINK)
        elif i == 7:
            title(ctx, "GAME KI DETAILS", 420, 98, "#E6E8FF", k=pop)
            browser_prop(ctx, self.header, t, u)
            sit(ctx, mixer, "raju", t, 240, 1275, .72, "smirk", ("thumbs", "point"), (1, -.2), -.07)
        else:
            title(ctx, "BUDGET CHHOTA", 402, 88, "#FFF6DD")
            title(ctx, "GAMING BADI!", 515, 114, AMBER, k=pop, angle=-.04)
            sit(ctx, mixer, "nikki", t, 200, 1070, .78, "happy", ("cheer", "down"))
            sit(ctx, mixer, "raju", t, 880, 1070, .8, "smirk", ("down", "cheer"))
            sit(ctx, mixer, "golu", t, 544, 902, 1.32, "excited", ("head", "pad"))
            counter(ctx, accent=AMBER)
            gamepad(ctx, 568, 1250, .86, rot=-.06, col="#4E436A")
        ctx.restore()

        if i in (2, 4, 7) and u < .17:
            cover = (1 - ease_out(u / .17)) * W
            ctx.move_to(-380, 0)
            ctx.line_to(cover, 0)
            ctx.line_to(cover - 380, H)
            ctx.line_to(-760, H)
            ctx.close_path()
            ctx.set_source_rgb(*hexc("#835DF4" if i == 2 else "#2CBDAD"))
            ctx.fill()

    def finish(self, ctx, t, u):
        field(ctx, VIOLET, "#232148", 538, 856)
        backlight(ctx, 550, 1220, 592, hexc(MINT), .25)
        track_particles(ctx, t, .8, AMBER)
        title(ctx, "GAMING BADI!", 436, 116, AMBER, k=.91 + .09 * ease_out(u / .3))
        frame_panel(ctx, 113, 554, 854, 147, MINT, "#1A3041", 38)
        label(ctx, "cheappcgames.in.net", 540, 626, 73, "#F2FFFD")
        sit(ctx, self.mixer, "nikki", t, 211, 1115, .94, "happy", ("cheer", "down"))
        sit(ctx, self.mixer, "raju", t, 864, 1110, .94, "smirk", ("down", "thumbs"))
        sit(ctx, self.mixer, "golu", t, 540, 1005, 1.12, "happy", ("hold", "hold"))
        counter(ctx, y=1425, accent=MINT)
        gamepad(ctx, 540, 1452, 1, rot=.035 * math.sin(t * 3), col="#443B66")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="Export frames for review without encoding video.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "out")
    args = parser.parse_args()
    required = [SCREENSHOT, LOGO, *(VOICE_DIR / f"{line[0]}.wav" for line in LINES),
                Path(FONTS) / "Baloo2.ttf", Path(FONTS) / "LuckiestGuy.ttf"]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("Missing render assets:\n  " + "\n  ".join(missing))
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    reel = Reel013()
    reel.frame(.82).write_to_png(str(output / "reel013_thumbnail.png"))
    if args.preview:
        for index, line in enumerate(reel.timeline, 1):
            t = line["start"] + .55 * (line["end"] - line["start"])
            reel.frame(t).write_to_png(str(output / f"reel013_scene_{index:02d}.png"))
        reel.frame(reel.endcard + .8).write_to_png(str(output / "reel013_scene_10.png"))
        return
    with TemporaryDirectory(prefix="reel013-", dir=output) as folder:
        mix = str(Path(folder) / "mix.wav")
        video = Path(folder) / "reel013.mp4"
        reel.mix(mix)
        encode(reel.frame, reel.mixer.NF, mix, str(video))
        video.replace(output / video.name)


if __name__ == "__main__":
    main()
