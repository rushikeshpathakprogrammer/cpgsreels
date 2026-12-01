"""Reel 016 — Sabke paas game hai!"""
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
    H, W, draw_character, ease_out, ease_out_back,
    fill_stroke, gamepad, genre_card, hexc, paint_text, rrect, shades, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, encode, load_voice, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
ROOM = ROOT / "assets/reel016/rgb_room.jpg"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel016"
PROOFS = ROOT / "assets/reel016/delivery_proofs.png"
AMBER, CYAN, PINK, MINT, WHITE = "#FFD360", "#70EBFF", "#FF90BD", "#95FFCE", "#FCF4FF"
INK = "#17112D"
DIALOGUE = [
    ("golu", ("BHAI! MERE SAARE DOST", "*NAYI GAMES* KHEL RAHE HAIN!")),
    ("golu", ("AUR MAIN PICHHLE *CHHE MAHINE* SE", "WAHI EK GAME KHEL RAHA HOON!")),
    ("nikki", ("BHAI, US GAME KE *NPC* BHI", "TUJHE PEHCHAANNE LAGE HONGE!")),
    ("golu", ("ZYADA *SACH* MAT BOL!",)),
    ("raju", ("*RUK!* NAYI GAMES KHELNE KE LIYE", "*HAZAARON RUPEES*", "KHARCH KARNA ZAROORI NAHI HAI!")),
    ("golu", ("TOH KYA MUJHE", "*LOTTERY* LAGNE WALI HAI?!")),
    ("raju", ("CHEAP PC GAMES STORE PE", "PC GAMES SIRF *100 RUPEES* SE", "START HOTE HAIN!")),
    ("raju", ("APNI PASAND AUR *BUDGET*", "KE HISAAB SE GAME CHOOSE KAR!")),
    ("golu", ("*ITNE OPTIONS?!*",)),
    ("nikki", ("PAR ITNE SASTE GAMES?", "*TRUST* KAISE KAREIN?")),
    ("raju", ("CHEAP PC GAMES STORE", "*GST* AUR *MSME* REGISTERED HAI!", "WEBSITE PE CUSTOMERS KE", "*DELIVERY PROOFS* BHI CHECK KAR SAKTE HO!")),
    ("nikki", ("ACHHA! MATLAB ORDER KARNE SE PEHLE", "KHUD *VERIFY* BHI KAR SAKTE HAIN!")),
    ("raju", ("EXACTLY! GAME KI *DETAILS*", "AUR *ACTIVATION CONDITIONS*", "BHI CHECK KAR LENA!")),
    ("golu", ("AB DOSTON KI GAMEPLAY NAHI DEKHUNGA...", "*KHUD KHELUNGA!*")),
    ("raju", ("TOH VISIT KARO", "*CHEAPPCGAMES.IN.NET*!")),
    ("golu", ("AB MERI BHI *GAMING ARC* SHURU!",)),
]
SCENES = ((0, 1, 3.2), (1, 4, 10), (4, 6, 16), (6, 9, 25),
          (9, 13, 41), (13, 14, 44.5), (14, 16, 49))
GENRES = [
    ("racing", "RACING", ("#327598", "#212D61")),
    ("action", "ACTION", ("#C4456F", "#48265F")),
    ("story", "STORY", ("#907246", "#513C66")),
]


def fit_audio(samples, pace):
    if pace <= 1.005:
        return samples
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
           "-af", f"atempo={pace:.6f}", "-f", "f32le", "pipe:1"]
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
        pace = min(1.27, max(1.0, total / available))
        for index, clip in enumerate(clips, first):
            clip = fit_audio(clip, pace)
            who, chunks = DIALOGUE[index]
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


def empty_wallet(c, x, y, opening):
    c.save()
    c.translate(x, y)
    c.rotate(-.10 + .12 * opening)
    side = 107 + 40 * opening
    rrect(c, -side, -72, 2 * side, 144, 21)
    fill_stroke(c, hexc("#8A5435"), 8, hexc(INK))
    rrect(c, -side + 16, -53, 2 * side - 32, 102, 12)
    fill_stroke(c, hexc("#3D2236"), 5, hexc("#D69A66"))
    stroke(c, [(0, -61), (0, 59)], "#AC6C49", 5, .74)
    stroke(c, [(-side + 22, 11), (-25, 11)], "#A26E58", 5, .83)
    stroke(c, [(23, 11), (side - 24, 11)], "#A26E58", 5, .83)
    c.restore()


def genre_row(c, u, y, scale=.76):
    for j, (kind, name, color) in enumerate(GENRES):
        k = max(.05, ease_out_back((u - .16 * j) / .40))
        genre_card(c, kind, name, 254 + j * 285, y + (1 - k) * 87, scale * k, 0, color)


def game_window(c, t, repeated, x=604, y=665):
    box(c, x, y, 347, 282, CYAN if repeated else MINT, "#1B2849", 29)
    title(c, "SAME GAME" if repeated else "NEW GAME", y + 49, 43,
          CYAN if repeated else MINT, x=x + 174, width=300)
    c.save()
    rrect(c, x + 26, y + 93, 294, 154, 13)
    c.clip()
    g = cairo.LinearGradient(0, y + 80, 0, y + 248)
    g.add_color_stop_rgb(0, *hexc("#614677"))
    g.add_color_stop_rgb(1, *hexc("#282B56"))
    c.set_source(g)
    c.paint()
    for j in range(8):
        px = x + 25 + (j * 54 - t * 24) % 340
        py = y + 154 + (j * 37) % 46
        box(c, px, py, 26, 95, "#4C5981", "#323762", 4)
    for px in (x + 141, x + 203):
        disk(c, px, y + 149, 9, AMBER)
    stroke(c, [(x + 140, y + 183), (x + 175, y + 201), (x + 207, y + 183)], "#A589B8", 5)
    c.restore()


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


class Reel016:
    def __init__(self):
        self.timeline, self.endcard = make_timeline()
        self.starts = [line["start"] for line in self.timeline]
        self.mixer = Mixer(self.timeline, self.endcard + 2.8, ["golu", "nikki", "raju"])
        self.proofs = cairo.ImageSurface.create_from_png(str(PROOFS))

    def mix(self, path):
        cues = {
            0: (.03, sfx.boom, .37), 1: (.16, sfx.error_buzz, .22),
            2: (.10, sfx.pop, .30), 3: (.05, sfx.sad_trombone, .27),
            4: (0, sfx.stamp, .47), 5: (.07, sfx.boing, .25),
            6: (.12, sfx.chaching, .38), 8: (.01, sfx.sparkle, .34),
            9: (.14, sfx.pop, .24), 10: (.22, sfx.stamp, .34),
            11: (.13, sfx.ding, .24), 13: (.09, sfx.whoosh, .31),
            14: (.19, sfx.pop, .31), 15: (.09, sfx.sparkle, .36),
        }
        for index, (delay, make, gain) in cues.items():
            self.mixer.add(make(), self.starts[index] + delay, gain)
        self.mixer.add(sfx.sparkle(), self.endcard + .1, .36)
        self.mixer.render(path, bpm=125, music_gain=.235)

    def actor(self, c, who, x, y, s, t, face, arms, look=(0, 0), lean=0):
        c.save()
        c.translate(x, y + 6 * math.sin(5 * t + x))
        c.rotate(lean)
        draw_character(c, who, 0, 0, s, mouth=self.mixer.mouth(who, t), expr=face,
                       t=t, arm=arms, look=look, blink=(t + x/170) % 3.8 < .1)
        c.restore()

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        if t >= self.endcard:
            self.finish(c, t, t - self.endcard)
            return surface
        i = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[i])
        accent = (CYAN, PINK, PINK, AMBER, MINT, AMBER, AMBER, CYAN, AMBER,
                  PINK, MINT, CYAN, MINT, CYAN, MINT, AMBER)[i]
        environment(c, t, u, accent, i in (0, 1, 2, 3, 9, 13, 15))
        c.save()
        z = 1 + (.035 if i in (0, 1, 3, 5, 8, 13, 15) else .02) * ease_out(u / 1.4)
        c.translate(540 + 13 * math.sin(u * 1.05), 920)
        c.scale(z, z)
        c.translate(-540, -920)
        self.shot(c, i, t, u)
        c.restore()
        if i in (4, 6, 13) and u < .145:
            start = (1 - ease_out(u / .145)) * 800
            c.move_to(-322, 0)
            c.line_to(start, 0)
            c.line_to(start - 375, H)
            c.line_to(-635, H)
            c.close_path()
            c.set_source_rgba(*hexc(accent), .63)
            c.fill()
        vignette(c)
        caption(c, self.timeline, t, cy=1500, size=60)
        logo_badge(c, path=str(LOGO), cx=921, cy=176, r=57, glow=hexc(accent))
        return surface

    def shot(self, c, i, t, u):
        a = self.actor
        pop = .83 + .17 * ease_out_back(u / .32)
        if i == 0:
            title(c, "SABKE PAAS", 351, 112, WHITE)
            title(c, "GAME HAI!", 474, 153, CYAN, zoom=pop, tilt=-.033)
            for j, (kind, label, colors) in enumerate(GENRES):
                k = .48 + .09 * ease_out((u - j * .12) / .52)
                genre_card(c, kind, label, 273 + 263*j, 797 - 19*math.sin(j + t*2), k, t, colors)
            a(c, "golu", 540, 1150, 1.38, t, "shock", ("head", "head"), (0, -.3))
        elif i == 1:
            title(c, "6 MAHINE SE...", 376, 116, AMBER)
            title(c, "WAHI EK GAME", 493, 105, WHITE, zoom=pop)
            game_window(c, t, True)
            empty_wallet(c, 686, 1146, ease_out(u / .61))
            a(c, "golu", 295, 1057, 1.35, t, "cry", ("head", "hold"), (1, .02), -.065)
        elif i == 2:
            title(c, "NPC BHI PEHCHAANE!", 429, 106, PINK, zoom=pop, tilt=-.035)
            game_window(c, t, True, 154, 635)
            pill(c, "TU PHIR AA GAYA?", 336, 962, 425, AMBER)
            a(c, "golu", 306, 1245, .79, t, "doubt", ("down", "head"), (1, -.3))
            a(c, "nikki", 760, 1014, 1.30, t, "laugh", ("shrug", "hip"), (-1, 0), -.06)
        elif i == 3:
            title(c, "ZYADA SACH MAT BOL!", 409, 117, AMBER, zoom=pop, tilt=-.04)
            a(c, "nikki", 846, 1130, .79, t, "smirk", ("hip", "down"), (-1, 0))
            a(c, "golu", 360, 1039, 1.47, t, "doubt", ("head", "shrug"), (1, .08))
        elif i == 4:
            for j in range(9):
                stroke(c, [(15 + 151*j, 1268), (740 + 151*j, 436)], MINT, 3, .20)
            title(c, "RUK!", 349, 185, MINT, zoom=pop, tilt=-.055)
            title(c, "HAZAARON RUPEES?", 519, 99)
            stroke(c, [(202, 579), (875, 562)], "#FF7096", 10, .92)
            a(c, "golu", 239, 1201, .84, t, "confused", ("head", "down"), (1, -.08))
            a(c, "raju", 690, 1092, 1.38, t, "smirk", ("up", "thumbs"), (-.75, -.4))
        elif i == 5:
            title(c, "MERI LOTTERY?!", 402, 132, AMBER, zoom=pop, tilt=-.042)
            for j, (x, y) in enumerate(((290, 722), (793, 694), (825, 994), (219, 946))):
                star(c, x, y + math.sin(t*4+j)*15, 41 - 5*j, n=4, inner=.28)
                c.set_source_rgba(*hexc(AMBER), .75)
                c.fill()
            a(c, "golu", 545, 1020, 1.42, t, "excited", ("cheer", "head"), (0, -.3))
        elif i == 6:
            title(c, "CHEAP PC GAMES STORE", 346, 85, CYAN)
            title(c, "PC GAMES FROM ₹100", 493, 118, AMBER, display=False, zoom=pop)
            box(c, 99, 632, 882, 463, MINT, "#1E284A", 32)
            title(c, "cheappcgames.in.net", 691, 53, WHITE, display=False)
            genre_row(c, u, 877, .655)
            a(c, "raju", 624, 1282, .93, t, "smirk", ("thumbs", "hold"), (-.35, -.7))
        elif i == 7:
            title(c, "APNI PASAND", 353, 116, CYAN)
            title(c, "APNA BUDGET", 475, 114, AMBER, zoom=pop)
            genre_row(c, u, 879, .82)
            a(c, "raju", 692, 1239, .93, t, "smirk", ("up", "thumbs"), (-.75, -.74))
        elif i == 8:
            title(c, "ITNE OPTIONS?!", 391, 147, AMBER, zoom=pop, tilt=-.045)
            genre_row(c, u + .55, 760, .68)
            a(c, "golu", 539, 1081, 1.43, t, "excited", ("cheer", "thumbs"), (0, -.35))
        elif i == 9:
            title(c, "TRUST KAISE KAREIN?", 431, 110, PINK, zoom=pop)
            pill(c, "DELIVERY KA PROOF?", 540, 755, 721, MINT)
            a(c, "nikki", 542, 1114, 1.37, t, "doubt", ("shrug", "hip"), (0, -.2))
        elif i == 10:
            pivot = (self.timeline[i]["end"] - self.starts[i]) * .52
            if u < pivot:
                title(c, "CHEAP PC GAMES STORE", 409, 88)
                tag(c, "GST REGISTERED", 540, 688, 820, CYAN)
                if u > .68:
                    tag(c, "MSME REGISTERED", 540, 856, 820, MINT)
                a(c, "raju", 582, 1196, 1.03, t, "smirk", ("thumbs", "hold"), (0, -.7))
            else:
                title(c, "DELIVERY PROOFS", 399, 105, MINT)
                title(c, "PAST CUSTOMER ORDERS", 515, 53, WHITE, display=False)
                proof_card(c, self.proofs, u - pivot)
                a(c, "raju", 830, 1315, .65, t, "smirk", ("up", "down"), (-1, -.55))
        elif i == 11:
            title(c, "KHUD VERIFY KARO", 400, 105, CYAN)
            title(c, "PAST WHATSAPP DELIVERIES ON OUR SITE", 510, 44, WHITE, display=False)
            proof_card(c, self.proofs, u)
            a(c, "nikki", 779, 1311, .76, t, "smirk", ("up", "hip"), (-1, -.50))
        elif i == 12:
            title(c, "ORDER SE PEHLE", 415, 111, MINT)
            tag(c, "GAME DETAILS", 540, 672, 790, CYAN)
            tag(c, "ACTIVATION CONDITIONS", 540, 840, 790, AMBER)
            a(c, "raju", 555, 1194, 1.07, t, "smirk", ("thumbs", "hold"), (0, -.4))
        elif i == 13:
            title(c, "AB KHUD KHELUNGA!", 427, 117, CYAN, zoom=pop, tilt=-.037)
            a(c, "golu", 540, 1032, 1.42, t, "excited", ("hold", "pad"))
            gamepad(c, 556, 1322, 1.22, rot=-.06 + .035 * math.sin(t*5), col="#454B86")
        elif i == 14:
            title(c, "APNI NEXT GAME CHUNO", 435, 99, MINT, zoom=pop)
            box(c, 99, 680, 882, 136, MINT, "#233859", 32)
            title(c, "cheappcgames.in.net", 749, 84, WHITE, display=False, width=812)
            a(c, "raju", 541, 1150, 1.23, t, "smirk", ("thumbs", "point"))
        else:
            title(c, "GAMING ARC", 375, 131, CYAN)
            title(c, "SHURU!", 532, 190, AMBER, zoom=pop, tilt=-.048)
            c.save()
            c.translate(555, 1038)
            a(c, "golu", 0, 0, 1.43, t, "happy", ("hold", "pad"))
            shades(c, 0, -6 + 6 * math.sin(t * 5), 1.43)
            c.restore()
            gamepad(c, 570, 1328, 1.11, rot=-.085, col="#454B86")

    def finish(self, c, t, u):
        environment(c, t, u, AMBER, False)
        backlight(c, 536, 842, 708, hexc("#553EE2"), .32)
        title(c, "CHEAP PC GAMES STORE", 319, 63, CYAN)
        title(c, "YOUR GAMING ERA", 474, 127, WHITE)
        title(c, "STARTS HERE!", 639, 159, AMBER, tilt=-.034,
              zoom=.87 + .13 * ease_out_back(u / .42))
        box(c, 105, 810, 870, 153, AMBER, "#3B2851", 34)
        title(c, "PC GAMES FROM ₹100", 886, 104, AMBER, display=False, width=806)
        pill(c, "GST & MSME REGISTERED", 540, 1062, 743, MINT)
        rrect(c, 102, 1206, 876, 139, 34)
        c.set_source_rgb(*hexc(MINT))
        c.fill()
        title(c, "cheappcgames.in.net", 1277, 82, "#1B3049", display=False, width=822)
        for j, (x, y) in enumerate(((121, 734), (936, 746), (125, 1423), (961, 1414))):
            star(c, x, y + 8*math.sin(t*4+j), 18, n=4, inner=.26)
            c.set_source_rgba(*hexc((CYAN, AMBER, PINK, MINT)[j]), .68)
            c.fill()
        gamepad(c, 540, 1548 + 9*math.sin(t*3), 1.43, rot=-.13, col="#3F4877")
        vignette(c)
        logo_badge(c, path=str(LOGO), cx=921, cy=176, r=57, glow=hexc(AMBER))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "out")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir) + os.sep
    required = [ROOM, LOGO, PROOFS, font_dir / "LuckiestGuy.ttf", font_dir / "Baloo2.ttf",
                *(VOICES / f"{i:02d}.wav" for i in range(1, len(DIALOGUE) + 1))]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("Missing render assets:\n  " + "\n  ".join(missing))
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    reel = Reel016()
    print("duration", reel.mixer.NF / FPS, "end card", round(reel.endcard, 3), flush=True)
    print([(line["id"], round(line["start"], 2), round(line["end"], 2)) for line in reel.timeline], flush=True)
    if args.preview:
        for n, line in enumerate(reel.timeline, 1):
            sample = line["start"] + (line["end"] - line["start"]) * .62
            reel.frame(sample).write_to_png(str(output / f"shot-{n:02d}.png"))
        reel.frame(reel.starts[10] + .8).write_to_png(str(output / "shot-00.png"))
        reel.frame(reel.endcard + .85).write_to_png(str(output / "shot-17.png"))
        return
    with TemporaryDirectory(prefix="reel016-", dir=output) as scratch:
        wav = Path(scratch) / "mix.wav"
        video = Path(scratch) / "reel016-sabke-paas-game.mp4"
        reel.mix(str(wav))
        encode(reel.frame, reel.mixer.NF, str(wav), str(video))
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(video),
                        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
        video.replace(output / video.name)


if __name__ == "__main__":
    main()
