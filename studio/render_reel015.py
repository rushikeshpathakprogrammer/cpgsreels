"""Reel 015 — Game khareedu ya naya PC?"""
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
    fill_stroke, gamepad, genre_card, hexc, paint_text, rrect, shades, skull, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, encode, load_voice, logo_badge, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
ROOM = ROOT / "assets/reel015/rgb_room.jpg"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel015"
AMBER, CYAN, PINK, MINT, WHITE = "#FFD360", "#70EBFF", "#FF90BD", "#95FFCE", "#FCF4FF"
INK = "#17112D"
DIALOGUE = [
    ("golu", ("BHAI! MERA PC TOH", "GAME SE ZYADA", "*LOADING SCREEN* CHALATA HAI!")),
    ("golu", ("LAGTA HAI GAMING KE LIYE", "*NAYA PC* LENA PADEGA!")),
    ("nikki", ("*PAISE* HAIN TERE PAAS?",)),
    ("golu", ("WOH *PERSONAL ATTACK*", "KYUN KAR RAHI HAI?")),
    ("raju", ("PROBLEM HAMESHA TERA PC NAHI HOTA.", "KABHI-KABHI TERI *GAME KI CHOICE* HOTI HAI!")),
    ("golu", ("*HAIN?!*",)),
    ("raju", ("HAR ACHHI GAME KE LIYE", "*POWERFUL PC* ZAROORI NAHI HOTA!")),
    ("raju", ("APNE PC KI *SPECIFICATIONS* CHECK KAR,", "AUR USKE HISAAB SE", "*RACING*, *ACTION* YA *STORY*", "GAMES CHOOSE KAR!")),
    ("nikki", ("GAME KHELNA HAI,", "PC KO *ICU* MEIN NAHI BHEJNA!")),
    ("raju", ("CHEAP PC GAMES STORE PE GAMES EXPLORE KAR.", "JAHAN PC GAMES SIRF", "*100 RUPEES* SE START HOTE HAIN!")),
    ("golu", ("MATLAB BINA NAYA PC LIYE", "BHI *GAMING* HO SAKTI HAI?!")),
    ("raju", ("BILKUL!", "BAS *COMPATIBILITY* CHECK KAR LENA!")),
    ("golu", ("*PC PURANA HAI...*", "*GAMER NAHI!*")),
    ("raju", ("VISIT KARO", "*CHEAPPCGAMES.IN.NET*!")),
]
# Each group uses its script window where the voice pacing allows it.
SCENES = ((0, 1, 3), (1, 4, 7), (4, 6, 12), (6, 9, 23), (9, 12, 32), (12, 14, 37.6))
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
        pace = min(1.40, max(1.0, total / available))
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


def monitor(c, t, x, y, width, pulse=False):
    c.save()
    c.translate(x, y)
    c.scale(width / 430, width / 430)
    backlight(c, 215, 151, 325, hexc(CYAN if pulse else "#6259EA"), .48)
    box(c, 0, 0, 430, 274, "#A299CE", "#524882", 29)
    box(c, 21, 22, 388, 209, "#8B80BA", "#1A254C", 24)
    c.save()
    rrect(c, 26, 27, 378, 199, 19)
    c.clip()
    backlight(c, 209, 114, 276, hexc("#7B5EF1"), .43)
    for j in range(27):
        row = 29 + j * 7
        stroke(c, [(28, row), (401, row)], "#7275BC", 2, .17)
    c.restore()
    if pulse:
        p = 17 * math.sin(t * 8)
        stroke(c, [(53, 126), (111, 126), (131, 111), (156, 133), (174, 64 + p),
                   (203, 166), (225, 125), (379, 125)], MINT, 6)
        title(c, "PC ICU?", 185, 40, PINK, x=212, width=300)
    else:
        title(c, "LOADING...", 102, 67, WHITE, x=213, width=338, display=False)
        box(c, 64, 143, 302, 20, "#7462A5", "#41365E", 8)
        wave = 78 + 9 * math.sin(t * 7)
        rrect(c, 64, 143, wave, 20, 8)
        c.set_source_rgb(*hexc(CYAN))
        c.fill()
    disk(c, 379, 252, 7, "#FB728A")
    box(c, 171, 273, 82, 55, "#6C6193", "#39335B", 14)
    box(c, 129, 308, 170, 18, "#786B9E", "#413663", 8)
    c.restore()


def tower(c, t, x, y):
    box(c, x, y, 143, 225, "#74689A", "#4B426B", 18)
    for j in range(3):
        stroke(c, [(x + 19, y + 29 + j * 22), (x + 120, y + 29 + j * 22)],
               "#2D2B53", 10)
    disk(c, x + 71, y + 97, 9, "#FF785E")
    for j in range(7):
        k = (t * 35 + j * 41) % 250
        px = x + 69 + 36 * math.sin(k / 36 + j * .5)
        py = y - 10 - k
        r = 13 + k / 9
        disk(c, px, py, r + 3, "#504078", .94 - k / 430)
        disk(c, px, py, r, "#BAA9D9", .86 - k / 470)
        disk(c, px - 5, py - 8, r * .47, "#E4D3F9", .55 - k / 700)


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


class Reel015:
    def __init__(self):
        self.timeline, self.endcard = make_timeline()
        self.starts = [entry["start"] for entry in self.timeline]
        self.mixer = Mixer(self.timeline, max(40.25, self.endcard + 2.76), ["golu", "nikki", "raju"])

    def mix(self, path):
        cues = [(0, .10, sfx.error_buzz, .27), (1, .10, sfx.whoosh, .28),
                (2, .13, sfx.pop, .36), (3, .11, sfx.sad_trombone, .31),
                (4, .01, sfx.stamp, .48), (5, .05, sfx.boing, .28),
                (7, .21, sfx.ding, .31), (8, .53, sfx.error_buzz, .22),
                (9, .24, sfx.chaching, .40), (10, .16, sfx.pop, .32),
                (12, .18, sfx.sparkle, .38), (13, .19, sfx.whoosh, .28)]
        for i, delay, make_sound, gain in cues:
            self.mixer.add(make_sound(), self.starts[i] + delay, gain)
        self.mixer.add(sfx.sparkle(), self.endcard, .34)
        self.mixer.render(path, bpm=122, music_gain=.23)

    def actor(self, c, who, x, y, scale, t, face, arms, gaze=(0, 0), lean=0):
        c.save()
        c.translate(x, y + 7 * math.sin(t * 4 + x))
        c.rotate(lean)
        draw_character(c, who, 0, 0, scale, mouth=self.mixer.mouth(who, t), expr=face,
                       t=t, arm=arms, look=gaze, blink=(t + x * .002) % 3.3 < .095)
        c.restore()

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        if t >= self.endcard:
            self.finish(c, t, t - self.endcard)
            return surface

        i = max(0, bisect_right(self.starts, t) - 1)
        u = max(0, t - self.starts[i])
        accent = (CYAN, AMBER, PINK, PINK, MINT, AMBER, MINT, CYAN, PINK, MINT, AMBER, MINT, CYAN, MINT)[i]
        environment(c, t, u, accent, i in (0, 1, 2, 3, 5, 8, 12))
        c.save()
        zoom = 1 + (.05 if i in (0, 3, 4, 10) else .025) * ease_out(u / 1.1)
        c.translate(541 + 15 * math.sin(u * 1.1), 902)
        c.scale(zoom, zoom)
        c.translate(-541, -902)
        self.shot(c, i, t, u)
        c.restore()
        if i in (4, 9, 12) and 0 <= u < .13:
            shift = 800 * (1 - ease_out(u / .13))
            c.move_to(-320, 0)
            c.line_to(shift, 0)
            c.line_to(shift - 351, H)
            c.line_to(-610, H)
            c.close_path()
            c.set_source_rgba(*hexc(accent), .70)
            c.fill()
        vignette(c)
        caption(c, self.timeline, t, cy=1491, size=65)
        logo_badge(c, path=str(LOGO), cx=924, cy=183, r=57, glow=hexc(accent))
        return surface

    def shot(self, c, i, t, u):
        a = self.actor
        pop = .82 + .18 * ease_out_back(u / .34)
        if i == 0:
            title(c, "LOW-END PC GAMERS", 412, 108, AMBER, x=495, width=855, zoom=pop, tilt=-.028)
            skull(c, 955, 410, 37)
            monitor(c, t, 526, 656, 430)
            tower(c, t, 791, 989)
            a(c, "golu", 318, 1035, 1.49, t, "shock", ("head", "head"), (1, -.28), -.06)
        elif i == 1:
            title(c, "NAYA PC LENA PADEGA?", 409, 105, CYAN, zoom=pop)
            monitor(c, t, 565, 665, 375)
            a(c, "golu", 353, 1080, 1.37, t, "confused", ("shrug", "head"), (1, 0))
        elif i == 2:
            title(c, "PAISE HAIN?", 408, 135, PINK, zoom=pop, tilt=-.045)
            a(c, "golu", 271, 1120, .98, t, "confused", ("hold", "down"), (1, 0))
            a(c, "nikki", 753, 997, 1.34, t, "doubt", ("shrug", "hip"), (-1, .15), -.06)
        elif i == 3:
            title(c, "PERSONAL ATTACK?!", 430, 101, PINK, zoom=pop)
            a(c, "nikki", 835, 1134, .68, t, "laugh", ("hip", "down"), (-1, 0))
            a(c, "golu", 355, 979, 1.29, t, "shock", ("head", "hold"), (1, .5))
            rise = ease_out(u / .4)
            empty_wallet(c, 649, 1125 - 70 * rise, rise)
            for j in range(3):
                x = 731 + 31 * math.sin(t * 8 + j)
                y = 937 - ((t * 96 + j * 44) % 157)
                disk(c, x, y, 4 + j % 2, AMBER, .55)
        elif i == 4:
            title(c, "RUK!", 367, 162, MINT, zoom=pop, tilt=-.065)
            title(c, "GAME KI CHOICE DEKH", 517, 96)
            genre_row(c, u, 811, .68)
            a(c, "raju", 653, 1132, 1.20, t, "smirk", ("up", "thumbs"), (-.7, -.25))
            a(c, "golu", 222, 1211, .79, t, "confused", ("head", "down"), (1, .12))
        elif i == 5:
            title(c, "HAIN?!", 419, 165, AMBER, zoom=pop, tilt=-.06)
            a(c, "golu", 543, 1029, 1.70, t, "shock", ("head", "head"))
            for j, x in enumerate((226, 855)):
                title(c, "?", 684 + 28 * math.sin(t * 6 + j), 99, AMBER, x=x, tilt=(-1)**j * .18)
        elif i == 6:
            title(c, "HAR GAME KO", 384, 85)
            title(c, "POWERFUL PC NAHI CHAHIYE", 488, 88, MINT, zoom=pop)
            gamepad(c, 320, 813, 1.54, rot=-.15, col="#426389")
            a(c, "raju", 711, 1010, 1.32, t, "smirk", ("point", "down"), (-1, -.32))
        elif i == 7:
            title(c, "PEHLE SPECS CHECK", 403, 97, CYAN, zoom=pop)
            for j, label in enumerate(("CPU", "GPU", "RAM")):
                pill(c, label, 254 + j * 286, 646, 232, (CYAN, PINK, AMBER)[j])
            genre_row(c, max(0, u - .65), 945, .77)
            a(c, "raju", 758, 1253, .74, t, "smirk", ("up", "down"), (-1, -.8))
        elif i == 8:
            title(c, "PC KO ICU MAT BHEJ!", 419, 108, PINK, zoom=pop, tilt=-.038)
            monitor(c, t, 127, 680, 433, pulse=True)
            a(c, "nikki", 771, 1051, 1.29, t, "smirk", ("point", "hip"), (-1, -.23), -.046)
        elif i == 9:
            title(c, "CHEAP PC GAMES STORE", 366, 85, MINT)
            title(c, "GAMES FROM ₹100", 509, 120, AMBER, display=False, zoom=pop)
            box(c, 101, 637, 878, 437, MINT, "#1A2643", 32)
            title(c, "cheappcgames.in.net", 691, 51, WHITE, display=False)
            genre_row(c, u, 881, .66)
            a(c, "raju", 614, 1289, .93, t, "smirk", ("thumbs", "hold"), (-.3, -.7))
        elif i == 10:
            title(c, "BINA NAYA PC LIYE?", 417, 106, AMBER, zoom=pop)
            genre_row(c, u, 759, .56)
            a(c, "golu", 537, 1074, 1.38, t, "excited", ("cheer", "thumbs"), (0, -.4))
        elif i == 11:
            title(c, "COMPATIBILITY CHECK", 418, 103, MINT, zoom=pop)
            pill(c, "MATCH YOUR PC", 540, 695, 720, CYAN)
            for j, label in enumerate(("CPU", "GPU", "RAM")):
                pill(c, label, 254 + j * 286, 849, 232, (CYAN, PINK, AMBER)[j])
            a(c, "raju", 653, 1163, 1.11, t, "smirk", ("up", "thumbs"), (0, -.4))
        elif i == 12:
            title(c, "PC PURANA HAI...", 390, 94, WHITE)
            title(c, "GAMER NAHI!", 506, 124, AMBER, zoom=pop, tilt=-.04)
            c.save()
            c.translate(563, 1010)
            a(c, "golu", 0, 0, 1.34, t, "happy", ("hold", "pad"))
            shades(c, 0, -5 + 7 * math.sin(t * 4), 1.34)
            c.restore()
            gamepad(c, 601, 1357, 1.08, rot=.045 * math.sin(t * 4), col="#373659")
        else:
            title(c, "APNI NEXT GAME CHUNO", 409, 98, MINT, zoom=pop)
            box(c, 103, 629, 874, 143, MINT, "#233857", 35)
            title(c, "cheappcgames.in.net", 698, 81, WHITE, display=False, width=810)
            a(c, "raju", 540, 1141, 1.23, t, "smirk", ("thumbs", "point"), (0, -.4))

    def finish(self, c, t, u):
        environment(c, t, u, AMBER, False)
        backlight(c, 540, 920, 770, hexc("#634CED"), .27)
        title(c, "CHEAP PC GAMES STORE", 349, 68, CYAN)
        title(c, "PC PURANA.", 514, 141, WHITE)
        title(c, "GAMING NAYI.", 688, 156, AMBER, tilt=-.035)
        k = .89 + .11 * ease_out_back(u / .43)
        box(c, 103, 878, 874, 158, AMBER, "#37284E", 37)
        title(c, "GAMES FROM ₹100", 957, 112, AMBER, display=False, zoom=k, width=808)
        c.save()
        rrect(c, 102, 1140, 876, 141, 34)
        c.set_source_rgb(*hexc(MINT))
        c.fill()
        c.restore()
        title(c, "cheappcgames.in.net", 1210, 81, "#1B3049", display=False, width=805)
        backlight(c, 540, 1544, 324, hexc(CYAN), .17)
        gamepad(c, 540, 1519 + 8 * math.sin(t * 3), 1.49, rot=-.12, col="#434977")
        for j, (x, y) in enumerate(((156, 791), (929, 774), (126, 1350), (910, 1362))):
            star(c, x, y + 8 * math.sin(t * 3 + j), 20, n=4, inner=.28)
            c.set_source_rgba(*hexc((CYAN, AMBER, PINK, MINT)[j]), .82)
            c.fill()
        vignette(c)
        logo_badge(c, path=str(LOGO), cx=924, cy=183, r=57, glow=hexc(AMBER))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "out")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir) + os.sep
    required = [ROOM, LOGO, font_dir / "LuckiestGuy.ttf", font_dir / "Baloo2.ttf",
                *(VOICES / f"{i:02d}.wav" for i in range(1, len(DIALOGUE) + 1))]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing render assets:\n  " + "\n  ".join(missing))

    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    reel = Reel015()
    print("duration", reel.mixer.NF / FPS, "end card", round(reel.endcard, 3), flush=True)
    print([(line["id"], round(line["start"], 2), round(line["end"], 2)) for line in reel.timeline], flush=True)
    if args.preview:
        for n, line in enumerate(reel.timeline, 1):
            sample = line["start"] + (line["end"] - line["start"]) * .62
            reel.frame(sample).write_to_png(str(output / f"shot-{n:02d}.png"))
        reel.frame(reel.endcard + .85).write_to_png(str(output / "shot-15.png"))
        return
    with TemporaryDirectory(prefix="reel015-", dir=output) as scratch:
        wav = Path(scratch) / "mix.wav"
        video = Path(scratch) / "reel015-low-end-pc.mp4"
        reel.mix(str(wav))
        encode(reel.frame, reel.mixer.NF, str(wav), str(video))
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(video),
                        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
        video.replace(output / video.name)


if __name__ == "__main__":
    main()
