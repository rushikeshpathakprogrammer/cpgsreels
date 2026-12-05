"""Reel 017 — Mera wallet mujhse baat kar raha hai!"""
import argparse
from bisect import bisect_right
from functools import lru_cache
from io import BytesIO
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cairo
import numpy as np
from PIL import Image

import draw
from draw import (
    H, W, burst_bg, draw_character, ease_out, ease_out_back,
    fill_stroke, gamepad, genre_card, hexc, paint_text, rrect, shades, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, encode, load_voice, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
ROOM = ROOT / "assets/reel017/rgb_room.jpg"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel017"
PROOFS = ROOT / "assets/reel017/delivery_proofs.png"
SHOP = ROOT / "assets/reel017/shop_header.png"
AMBER, CYAN, PINK, MINT, WHITE = "#FFD360", "#70EBFF", "#FF90BD", "#95FFCE", "#FCF4FF"
INK = "#17112D"
DIALOGUE = [
    ("golu", ("YE GAME *3000 RUPEES* KI HAI?!", "GAME KHAREED RAHA HOON", "YA ZAMEEN?!")),
    ("wallet", ("BHAI, MERE BHI GHAR PARIVAAR HAIN...", "*MUJHE BAKSH DE!*")),
    ("golu", ("AB MERA *WALLET* BHI", "MUJHE TAANE MAAR RAHA HAI!")),
    ("raju", ("*RUK!* GAME KHELNE KA SHAUK RAKH,", "*WALLET KHAALI* KARNE KA NAHI!")),
    ("golu", ("TOH BHAI, *KARUN KYA?!*",)),
    ("raju", ("CHEAP PC GAMES STORE PE", "PC GAMES SIRF *100 RUPEES* SE", "START HOTE HAIN!")),
    ("raju", ("APNI FAVOURITE GAME *SEARCH* KAR", "AUR *BUDGET* KE HISAAB SE CHOOSE KAR!")),
    ("golu", ("YE BAAT PEHLE", "*NAHI BATA SAKTA THA?!*",)),
    ("nikki", ("PAR ITNE SASTE GAMES?", "*GENUINE STORE* HAI?")),
    ("raju", ("*GST AUR MSME REGISTERED* BUSINESS HAI!", "WEBSITE PAR CUSTOMERS KE", "*DELIVERY PROOFS* BHI AVAILABLE HAIN!")),
    ("raju", ("ORDER KARNE SE PEHLE", "*GAME DETAILS* AUR", "*ACTIVATION CONDITIONS* KHUD CHECK KAR LENA!")),
    ("nikki", ("AB HUI NA *SMART SHOPPING!*",)),
    ("wallet", ("THANK YOU RAJU!", "AAJ MERI *JAAN BACH GAYI!*")),
    ("golu", ("BHAI, AB YE MERA WALLET HAI", "YA *TERA FAN?!*",)),
    ("raju", ("VISIT KARO", "*CHEAPPCGAMES.IN.NET*!")),
    ("golu", ("*GAMING FULL ON!*", "BUDGET CONTROL MEIN!")),
]
SCENES = ((0, 1, 4), (1, 3, 9), (3, 5, 15), (5, 8, 23),
          (8, 12, 34), (12, 14, 41), (14, 16, 46))
GENRES = [
    ("racing", "RACING", ("#327598", "#212D61")),
    ("action", "ACTION", ("#C4456F", "#48265F")),
    ("story", "STORY", ("#907246", "#513C66")),
]


def fit_audio(samples, pace, is_wallet):
    pitch = 1.09 if is_wallet else 1.0
    if pace <= 1.005 and not is_wallet:
        return samples
    filters = f"asetrate={round(SR * pitch)},aresample={SR},atempo={pace / pitch:.6f}"
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
           "-af", filters, "-f", "f32le", "pipe:1"]
    result = subprocess.run(cmd, input=samples.astype("<f4", copy=False).tobytes(),
                            capture_output=True, check=True)
    return np.frombuffer(result.stdout, dtype="<f4")


def make_timeline():
    timeline = []
    at = .06
    for first, stop, mark in SCENES:
        clips = [load_voice(VOICES / f"{index + 1:02d}.wav") for index in range(first, stop)]
        total = sum(len(clip) for clip in clips) / SR
        gap = .105
        available = max(1.0, mark - at - gap * len(clips))
        pace = min(1.42, max(1.0, total / available))
        for index, clip in enumerate(clips, first):
            who, chunks = DIALOGUE[index]
            clip = fit_audio(clip, pace, who == "wallet")
            end = at + len(clip) / SR
            timeline.append(dict(id=f"{index + 1:02d}", spk=who, start=at, end=end,
                                 chunks=chunks, audio=clip))
            at = end + gap
        at = max(at, mark)
    return timeline, at


def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))


def stroke(c, coords, color, width=4, alpha=1):
    c.move_to(*coords[0])
    for point in coords[1:]:
        c.line_to(*point)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(width)
    c.set_source_rgba(*hexc(color), alpha)
    c.stroke()


def disk(c, x, y, radius, color, alpha=1):
    c.arc(x, y, radius, 0, math.tau)
    c.set_source_rgba(*hexc(color), alpha)
    c.fill()


def box(c, x, y, w, h, color, fill="#262343", r=26):
    rrect(c, x + 7, y + 9, w, h, r)
    c.set_source_rgb(*hexc("#120F2C"))
    c.fill()
    rrect(c, x, y, w, h, r)
    fill_stroke(c, hexc(fill), 4, hexc(color))


def title(c, text, y, size, color=WHITE, *, x=540, width=946, display=True, zoom=1, tilt=0):
    style = dict(font="LuckiestGuy.ttf" if display else "Baloo2.ttf",
                 fill=rgb(color), stroke=rgb(INK), sw=max(3, size // 13) if display else 0, pad=7)
    _, actual, _, _ = text_surface(text, size, **style)
    paint_text(c, text, x, y, size, scale=min(zoom, width / actual), rot=tilt, **style)


def pill(c, label, x, y, width, color):
    box(c, x - width / 2, y - 37, width, 74, color, r=20)
    title(c, label, y + 1, 42, x=x, width=width - 22, display=False)


@lru_cache(maxsize=1)
def rgb_room():
    with Image.open(ROOM) as image:
        stream = BytesIO()
        image.convert("RGB").save(stream, format="PNG")
    stream.seek(0)
    return cairo.ImageSurface.create_from_png(stream)


def environment(c, t, u, accent, show_room):
    if show_room:
        surface = rgb_room()
        scale = max(W / surface.get_width(), H / surface.get_height()) * (1 + .025 * ease_out(u / 1.7))
        c.save()
        c.translate((W - surface.get_width() * scale) / 2, (H - surface.get_height() * scale) / 2)
        c.scale(scale, scale)
        c.set_source_surface(surface)
        c.paint()
        c.restore()
        c.set_source_rgba(.055, .022, .16, .42)
        c.paint()
    else:
        gradient = cairo.LinearGradient(0, 0, W, H)
        for offset, color in ((0, "#15132E"), (.53, "#342657"), (1, "#131832")):
            gradient.add_color_stop_rgb(offset, *hexc(color))
        c.set_source(gradient)
        c.paint()
        for j in range(10):
            x = 22 + j * 118
            stroke(c, [(x, 180), (x - 189, 970), (x + 53, H)], "#6A59AE", 2, .24)
    backlight(c, 535, 877, 835, hexc(accent), .23)
    for j in range(13):
        x = (106 + j * 132 + 27 * math.sin(t + j)) % W
        y = (580 + j * 177 - 31 * t) % 1490
        disk(c, x, y, 2 + j % 3, accent, .11 + (.14 if j % 3 else .29))


def genre_row(c, u, y, scale=.76):
    for j, (kind, name, color) in enumerate(GENRES):
        k = max(.05, ease_out_back((u - .16 * j) / .40))
        genre_card(c, kind, name, 254 + j * 285, y + (1 - k) * 87, scale * k, 0, color)


def proof_card(c, proof, u, y=618):
    box(c, 94, y, 892, 492, MINT, "#17253A", 31)
    c.save()
    rrect(c, 106, y + 12, 868, 468, 19)
    c.clip()
    s = 1 + .035 * ease_out(u / 1.56)
    c.translate(105 - (s - 1) * 425, y + 8 - (s - 1) * 229)
    c.scale(870 * s / proof.get_width(), 483 * s / proof.get_height())
    c.set_source_surface(proof)
    c.paint()
    c.restore()


def tag(c, text, x, y, width, color):
    box(c, x - width / 2, y - 50, width, 100, color, "#232144", 23)
    title(c, text, y, 57, WHITE, x=x, width=width - 31, display=False)


def wallet(c, x, y, s, t, mouth=0, happy=False, glasses=False):
    """Original billfold prop with a dedicated mouth envelope."""
    c.save()
    c.translate(x, y)
    c.rotate((.035 if happy else .022) * math.sin(7 * t))
    c.scale(s, s)
    rrect(c, -154, -112, 304, 220, 33)
    leather = cairo.LinearGradient(-148, -111, 120, 108)
    for offset, color in ((0, "#DEA56A"), (.54, "#A56A4A"), (1, "#804560")):
        leather.add_color_stop_rgb(offset, *hexc(color))
    c.set_source(leather)
    c.fill_preserve()
    c.set_source_rgb(*hexc(INK))
    c.set_line_width(7)
    c.stroke()
    c.save()
    c.set_dash([4, 7])
    rrect(c, -140, -98, 277, 190, 24)
    c.set_source_rgba(*hexc("#F8CA8D"), .80)
    c.set_line_width(2)
    c.stroke()
    c.restore()
    rrect(c, 104, -9, 64, 52, 13)
    fill_stroke(c, hexc("#73536A"), 5, hexc(INK))
    disk(c, 147, 17, 7, AMBER)

    blink = .12 if (t + .15) % 2.9 < .083 else 1
    for side in (-1, 1):
        cx = side * 52
        c.save()
        c.translate(cx, -21)
        c.scale(1, blink)
        c.arc(0, 0, 31, 0, math.tau)
        fill_stroke(c, (1, .963, .91), 4.8, hexc(INK))
        disk(c, -5 + 4 * math.sin(t * 4), 6 + (4 if happy else -2), 10, INK)
        disk(c, 0, 0, 3.3, WHITE)
        c.restore()
        arch = 5 * math.sin(t * 8) * mouth
        if happy:
            stroke(c, [(cx - 24, -62), (cx, -75 - arch), (cx + 23, -64)], INK, 5.6)
        else:
            stroke(c, [(cx - 23, -60 + side*11), (cx, -67 - arch),
                       (cx + 23, -60 - side*11)], INK, 5.6)
        if not happy:
            droplet = (t*71 + (25 if side == 1 else 0)) % 73
            dx, dy = cx + side*(22 + droplet*.48), 5 + droplet
            c.move_to(dx - 1, dy - 10)
            c.curve_to(dx - 13, dy + 10, dx - 9, dy + 19, dx, dy + 18)
            c.curve_to(dx + 10, dy + 17, dx + 12, dy + 7, dx - 1, dy - 10)
            fill_stroke(c, hexc(CYAN), 2.6, hexc("#3567A7"))
            disk(c, dx - 2, dy + 7, 3, WHITE, .8)

    if mouth > .065 or happy:
        height = 8 + mouth * 34 + (9 if happy else 0)
        c.save()
        c.translate(0, 46)
        c.scale(1, height / 21)
        c.arc(0, 0, 21, 0, math.tau)
        fill_stroke(c, hexc("#432435"), 4, hexc(INK))
        disk(c, 0, 9, 10, "#EC8C9D")
        c.restore()
    else:
        stroke(c, [(-20, 47), (0, 39), (22, 48)], INK, 5)
    if glasses:
        shades(c, 0, -18, .95)
    c.restore()


def price_monitor(c, t, x, y, w):
    c.save()
    c.translate(x, y)
    c.scale(w / 525, w / 525)
    backlight(c, 260, 152, 390, hexc("#FF456E"), .4)
    box(c, 0, 0, 525, 315, "#A39DE2", "#464174", 36)
    box(c, 28, 27, 469, 237, "#B16A9B", "#26234D", 23)
    title(c, "EXAMPLE GAME PRICE", 79, 34, "#FFD1D6", x=263, width=421, display=False)
    title(c, "₹3,000", 170, 134, "#FF8CA2", x=263, width=432, display=False)
    disk(c, 475, 290, 8, "#FF6879", .75 + .22*math.sin(t*16))
    box(c, 206, 319, 116, 47, "#6D6094", "#322F59", 9)
    c.restore()


def shop_screen(c, image, y):
    width, height = 846, 405
    box(c, 117, y, width, height, MINT, "#1D2647", 30)
    c.save()
    rrect(c, 130, y+11, 820, height-22, 20)
    c.clip()
    c.translate(130, y+11)
    c.scale(820/image.get_width(), (height-22)/image.get_height())
    c.set_source_surface(image)
    c.paint()
    c.restore()


def violin_cue():
    """A short bowed-string–style lament for the wallet."""
    notes = (440.0, 392.0, 349.2, 329.6)
    duration = .60
    x = np.arange(round(duration * SR), dtype=np.float32) / SR
    amp = np.minimum(1.0, x/.12) * np.minimum(1.0, (duration-x)/.14)
    out = []
    for freq in notes:
        vibrato = .17 * np.sin(2*np.pi*5.4*x)
        signal = sum(np.sin(i*(2*np.pi*freq*x + vibrato))/i**1.24 for i in range(1, 7))
        out.append(np.asarray(signal*amp*.13, dtype=np.float32))
    return np.concatenate(out)


class Reel017:
    def __init__(self):
        self.timeline, self.endcard = make_timeline()
        self.starts = [line["start"] for line in self.timeline]
        self.mixer = Mixer(self.timeline, self.endcard + 2.72, ["golu", "nikki", "raju", "wallet"])
        self.proofs = cairo.ImageSurface.create_from_png(str(PROOFS))
        self.shop = cairo.ImageSurface.create_from_png(str(SHOP))

    def mix(self, path):
        cues = [(0, .03, sfx.error_buzz, .3), (1, .08, sfx.pop, .27),
                (2, .11, sfx.boing, .28), (3, .03, sfx.stamp, .49),
                (5, .14, sfx.chaching, .44), (6, .09, sfx.whoosh, .27),
                (7, .11, sfx.pop, .28), (8, .09, sfx.boing, .24),
                (9, .24, sfx.stamp, .34), (11, .11, sfx.ding, .28),
                (12, .28, sfx.sparkle, .43), (13, .17, sfx.boing, .24),
                (14, .04, sfx.whoosh, .32), (15, .28, sfx.sparkle, .43)]
        for index, delay, fn, gain in cues:
            self.mixer.add(fn(), self.starts[index]+delay, gain)
        self.mixer.add(violin_cue(), self.starts[1]+.05, .41)
        self.mixer.add(sfx.sparkle(), self.endcard+.08, .32)
        self.mixer.render(path, bpm=124, music_gain=.215)

    def actor(self, c, who, x, y, s, t, face, arms, look=(0, 0), lean=0):
        c.save()
        c.translate(x, y + 6*math.sin(t*5+x))
        c.rotate(lean)
        draw_character(c, who, 0, 0, s, mouth=self.mixer.mouth(who,t), expr=face,
                       arm=arms, t=t, look=look, blink=(t+x*.002)%3.4 < .10)
        c.restore()

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        if t >= self.endcard:
            self.finish(c, t, t-self.endcard)
            return surface
        i = max(0, bisect_right(self.starts, t)-1)
        u = max(0, t-self.starts[i])
        if i == 3 and u < .112:
            return self.frame(self.starts[3] - 1/FPS)
        accent = ("#FF6380", PINK, AMBER, MINT, CYAN, AMBER, CYAN, PINK,
                  PINK, MINT, CYAN, MINT, AMBER, PINK, MINT, AMBER)[i]
        if i == 3:
            burst_bg(c, t, c1="#22174C", c2="#4E317A", cy=870, speed=.15)
        else:
            environment(c, t, u, accent, i in (0, 1, 2, 7, 8, 12, 13, 15))
        c.save()
        z = 1 + (.045 if i in (0, 1, 2, 7, 12, 13, 15) else .022)*ease_out(u/1.1)
        bump = 9*math.sin(u*99)*max(0, 1-u/.36) if i == 0 else 0
        c.translate(540+bump, 921)
        c.scale(z, z)
        c.translate(-540, -921)
        self.shot(c, i, t, u)
        c.restore()
        if i == 0 and u < .22:
            c.set_source_rgba(1, .16, .33, .22*(1-u/.22))
            c.paint()
        if i in (3, 5, 12) and u < .14:
            x = 824*(1-ease_out(u/.14))
            c.move_to(-350, 0)
            c.line_to(x, 0)
            c.line_to(x-370, H)
            c.line_to(-676, H)
            c.close_path()
            c.set_source_rgba(*hexc(accent), .63)
            c.fill()
        vignette(c)
        caption(c, self.timeline, t, cy=1494, size=58)
        logo_badge(c, path=str(LOGO), cx=921, cy=173, r=56, glow=hexc(accent))
        return surface

    def shot(self, c, i, t, u):
        a = self.actor
        pop = .82 + .18 * ease_out_back(u / .34)
        if i == 0:
            title(c, "GAME KHAREEDU", 365, 102, WHITE)
            title(c, "YA ZAMEEN?!", 495, 132, "#FF82AF", zoom=pop, tilt=-.035)
            price_monitor(c, t, 472, 654, 500)
            a(c, "golu", 313, 1070, 1.43, t, "shock", ("head", "head"), (1, -.36), -.04)
        elif i == 1:
            title(c, "MERA WALLET BOL PADA!", 425, 99, PINK, zoom=pop)
            backlight(c, 545, 965, 480, hexc(PINK), .37)
            wallet(c, 534, 965, 2.23, t, self.mixer.mouth("wallet", t))
        elif i == 2:
            title(c, "TAANE BHI SUNO!", 417, 120, AMBER, zoom=pop, tilt=-.04)
            a(c, "golu", 376, 1066, 1.38, t, "shock", ("head", "shrug"), (1, 0), .025)
            wallet(c, 791, 1000, 1.0, t)
        elif i == 3:
            title(c, "RUK!", 359, 176, MINT, zoom=pop, tilt=-.051)
            title(c, "GAME KHELNE KA SHAUK RAKH", 513, 88, WHITE)
            for j in range(6):
                x = (115 + 164*j + u*(36+6*j)) % W
                y = 690 + (j*87 + u*137) % 472
                c.save()
                c.translate(x, y)
                c.rotate(.15*math.sin(t*4+j) + .22*(j%2-.5))
                box(c, -42, -21, 84, 42, MINT, "#416B6B", 7)
                title(c, "₹", 0, 35, WHITE, x=0, width=58, display=False)
                c.restore()
            a(c, "golu", 221, 1181, .83, t, "confused", ("head", "down"), (1, -.3))
            a(c, "raju", 698+120*(1-ease_out(u/.32)), 1083, 1.32, t, "smirk", ("up", "thumbs"), (-1, -.18))
        elif i == 4:
            title(c, "TOH KARUN KYA?!", 418, 132, CYAN, zoom=pop)
            a(c, "golu", 521, 1060, 1.47, t, "confused", ("head", "shrug"))
        elif i == 5:
            title(c, "CHEAP PC GAMES STORE", 351, 89, CYAN)
            title(c, "PC GAMES FROM ₹100", 500, 126, AMBER, display=False, zoom=pop)
            backlight(c, 539, 835, 494, hexc(AMBER), .28)
            genre_row(c, u, 849, .79)
            a(c, "raju", 674, 1263, .97, t, "smirk", ("up", "thumbs"), (-.8, -.65))
        elif i == 6:
            title(c, "FAVOURITE GAME SEARCH KAR", 389, 101, CYAN)
            pill(c, "APNA BUDGET  •  APNI PASAND", 540, 604, 857, AMBER)
            genre_row(c, u+.12, 895, .82)
            a(c, "raju", 710, 1261, .92, t, "smirk", ("up", "down"), (-.8, -.61))
        elif i == 7:
            title(c, "PEHLE KYUN NAHI BATAYA?!", 422, 106, PINK, zoom=pop)
            a(c, "golu", 388, 1062, 1.33, t, "excited", ("cheer", "head"), (.56, -.2))
            a(c, "raju", 853, 1186, .73, t, "smirk", ("down", "hip"), (-1, .1))
        elif i == 8:
            title(c, "GENUINE STORE HAI?", 421, 114, PINK, zoom=pop, tilt=-.03)
            c.save()
            c.rectangle(0, 0, W, 1300)
            c.rectangle(324, 1300, 432, H - 1300)
            c.clip()
            a(c, "nikki", 540, 1054, 1.35, t, "doubt", ("down", "down"), (0, -.1))
            c.restore()
            for points in (((310,1320),(470,1380),(674,1336)), ((772,1327),(622,1400),(407,1351))):
                stroke(c, points, "#241029", 107)
                stroke(c, points, "#FF5D8F", 87)
            for x, y in ((407,1351),(674,1336)):
                c.arc(x,y,34,0,math.tau)
                fill_stroke(c, hexc("#D49A6A"), 7, hexc(INK))
        elif i == 9:
            pivot = (self.timeline[i]["end"]-self.starts[i])*.49
            if u < pivot:
                title(c, "CHEAP PC GAMES STORE", 412, 89)
                tag(c, "GST REGISTERED", 540, 695, 819, MINT)
                if u > .56:
                    tag(c, "MSME REGISTERED", 540, 874, 819, CYAN)
                a(c, "raju", 549, 1224, .98, t, "smirk", ("thumbs", "hold"), (0, -.6))
            else:
                title(c, "DELIVERY PROOFS", 396, 108, MINT)
                title(c, "PAST CUSTOMER ORDERS", 516, 52, WHITE, display=False)
                proof_card(c, self.proofs, u-pivot)
                # Magnify the authentic message strip for phone-size playback.
                if u-pivot > .55:
                    box(c, 108, 1112, 690, 127, MINT, "#183647", 18)
                    c.save()
                    rrect(c, 121, 1123, 664, 101, 11)
                    c.clip()
                    c.translate(134, 1124)
                    c.scale(1.56, 1.54)
                    c.set_source_surface(self.proofs, -7, -419)
                    c.paint()
                    c.restore()
                a(c, "raju", 826, 1321, .67, t, "smirk", ("up", "down"), (-1, -.62))
        elif i == 10:
            title(c, "ORDER SE PEHLE", 415, 107, CYAN)
            tag(c, "GAME DETAILS", 540, 683, 792, CYAN)
            tag(c, "ACTIVATION CONDITIONS", 540, 865, 792, AMBER)
            a(c, "raju", 566, 1203, 1.03, t, "smirk", ("thumbs", "up"), (0, -.6))
        elif i == 11:
            title(c, "SMART SHOPPING!", 426, 127, MINT, zoom=pop)
            a(c, "nikki", 540, 1079, 1.33, t, "happy", ("thumbs", "hip"), (0, -.3))
        elif i == 12:
            title(c, "JAAN BACH GAYI!", 420, 119, AMBER, zoom=pop, tilt=-.045)
            for j in range(10):
                x = 95 + j * 92 + 21*math.sin(t*3+j)
                y = 732 + (j*163 + u*97) % 510
                star(c, x, y, 10+j%3*6, n=4, inner=.25)
                c.set_source_rgba(*hexc((CYAN, AMBER, PINK)[j%3]), .82)
                c.fill()
            wallet(c, 540, 980-47*ease_out(u/.44)+13*math.sin(t*9), 2.27, t,
                   self.mixer.mouth("wallet", t), u>.12, u>.66)
        elif i == 13:
            title(c, "MERA WALLET YA TERA FAN?!", 422, 107, PINK, zoom=pop)
            a(c, "nikki", 875, 1081, .83, t, "laugh", ("hip", "shrug"), (-1, 0))
            a(c, "raju", 723, 1208, .85, t, "happy", ("thumbs", "hip"), (-1, -.2))
            a(c, "golu", 288, 1037, 1.32, t, "confused", ("head", "shrug"), (1, -.17))
            bounce = 22 * math.sin(t * 9) * ease_out((u - 1.3) / .56)
            wallet(c, 714, 935 + bounce, .77, t, happy=True, glasses=True)
        elif i == 14:
            title(c, "APNI NEXT GAME DHUNDO", 365, 92, MINT)
            pill(c, "cheappcgames.in.net", 540, 514 + 30*(1-ease_out(u/.45)), 856, MINT)
            shop_screen(c, self.shop, 642)
            a(c, "nikki", 855, 1238, .75, t, "happy", ("hip", "up"), (-1, -.3))
            a(c, "golu", 211, 1252, .75, t, "excited", ("up", "hip"), (1, -.3))
            a(c, "raju", 530, 1162, .89, t, "smirk", ("thumbs", "thumbs"), (0, -.6))
        else:
            title(c, "GAMING FULL ON!", 356, 112, CYAN)
            title(c, "BUDGET CONTROL MEIN!", 494, 105, AMBER, zoom=pop, tilt=-.031)
            a(c, "golu", 389, 1072, 1.39, t, "excited", ("up", "hold"), (1, -.17))
            wallet(c, 791, 1001, 1.12, t, happy=True, glasses=True)

    def finish(self, c, t, u):
        environment(c, t, u, AMBER, False)
        backlight(c, 541, 858, 697, hexc("#6554FD"), .30)
        title(c, "CHEAP PC GAMES STORE", 303, 64, CYAN)
        title(c, "HAPPY GAMER.", 442, 132, WHITE)
        title(c, "HAPPY WALLET.", 596, 145, AMBER, tilt=-.036,
              zoom=.87+.13*ease_out_back(u/.39))
        box(c, 103, 792, 874, 145, AMBER, "#3B2959", 34)
        title(c, "PC GAMES FROM ₹100", 864, 106, AMBER, display=False, width=810)
        pill(c, "GST & MSME REGISTERED", 540, 1026, 744, MINT)
        rrect(c, 103, 1158, 874, 132, 30)
        c.set_source_rgb(*hexc(MINT))
        c.fill()
        title(c, "cheappcgames.in.net", 1226, 77, "#1B2947", display=False, width=815)
        wallet(c, 540, 1501+9*math.sin(t*5), .91, t, happy=True, glasses=True)
        vignette(c)
        logo_badge(c, path=str(LOGO), cx=921, cy=173, r=56, glow=hexc(AMBER))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT/"out")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir)+os.sep
    required = [ROOM, LOGO, PROOFS, SHOP, font_dir/"LuckiestGuy.ttf", font_dir/"Baloo2.ttf",
                *(VOICES/f"{i:02d}.wav" for i in range(1,len(DIALOGUE)+1))]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing assets:\n  " + "\n  ".join(missing))
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    reel = Reel017()
    print("duration", reel.mixer.NF/FPS, "end card", round(reel.endcard,3), flush=True)
    print([(line["id"],round(line["start"],2),round(line["end"],2)) for line in reel.timeline], flush=True)
    if args.preview:
        for n, line in enumerate(reel.timeline, 1):
            t = line["start"] + .66*(line["end"]-line["start"])
            reel.frame(t).write_to_png(str(out/f"shot-{n:02d}.png"))
        reel.frame(reel.starts[9]+.85).write_to_png(str(out/"shot-10a.png"))
        reel.frame(reel.endcard+.9).write_to_png(str(out/"shot-17.png"))
        return
    with TemporaryDirectory(prefix="reel017-", dir=out) as scratch:
        wav = Path(scratch)/"mix.wav"
        video = Path(scratch)/"reel017-talking-wallet.mp4"
        reel.mix(str(wav))
        encode(reel.frame, reel.mixer.NF, str(wav), str(video))
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),
                        "-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
        video.replace(out/video.name)


if __name__ == "__main__":
    main()
