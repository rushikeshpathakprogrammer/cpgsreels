"""Reel 018 — Detective Nikki."""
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
    H, W, clamp, confetti, draw_character, ease_out, ease_out_back,
    ellipse, fill_stroke, gamepad, hexc, paint_text, rrect, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, encode, load_voice, vignette
import sfx

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/reel018"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel018"
PRICE = "₹100"
GOLD, RED, MINT, CYAN = "#FFD26A", "#FF546B", "#A0F4C8", "#7FE1FC"
PINK, WHITE, INK = "#FF8BB3", "#FFF5E6", "#130F22"
DIALOGUE = [
    ("nikki", ("*₹100* MEIN PC GAME?!", "BHAI, *KUCH TOH GADBAD HAI!*")),
    ("golu", ("*CID* KO PHONE LAGAAUN?!",)),
    ("nikki", ("NAHI! AAJ HUM KHUD", "*INVESTIGATION* KARENGE!")),
    ("golu", ("DETECTIVE NIKKI *ON DUTY!*",)),
    ("raju", ("INVESTIGATION KARNA BILKUL SAHI HAI!", "ONLINE PAISE DENE SE PEHLE", "*BUSINESS VERIFY* KARNA ZAROORI HAI!")),
    ("nikki", ("ACHHA? TOH DIKHAO APNE *PROOFS!*",)),
    ("raju", ("CHEAP PC GAMES STORE", "*GST* REGISTERED HAI,", "*MSME* REGISTERED HAI,", "AUR WEBSITE PE ACTUAL", "*CUSTOMER DELIVERY PROOFS* HAIN!")),
    ("nikki", ("REGISTRATION? *CHECK!*",)),
    ("nikki", ("DELIVERY PROOFS? *CHECK!*",)),
    ("golu", ("DETECTIVE MADAM,", "MERA GAME BHI *CHECK* KAR LO!")),
    ("raju", ("ORDER SE PEHLE *GAME DETAILS*,", "*ACTIVATION PROCESS* AUR", "*CONDITIONS* BHI CHECK KAR LENA!")),
    ("nikki", ("PERFECT! PEHLE *VERIFY* KARO,", "PHIR *ORDER* KARO!")),
    ("golu", ("TOH MADAM, INVESTIGATION *KHATAM?*",)),
    ("nikki", ("HAAN! AB MERE LIYE BHI *GAME DHUND!*",)),
    ("golu", ("AREY! DETECTIVE SE *CUSTOMER* BAN GAYI?!",)),
    ("raju", ("TUM BHI KHUD CHECK KARO!", "VISIT *CHEAPPCGAMES.IN.NET!*")),
    ("golu", ("*CASE CLOSED!*", "*GAMING STARTED!*")),
]
SCENES = ((0, 2, 3), (2, 4, 8), (4, 6, 13), (6, 10, 27),
          (10, 12, 34), (12, 15, 40), (15, 17, 46))


def fit_audio(samples, pace):
    if pace <= 1.005:
        return samples
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
         "-i", "pipe:0", "-af", f"atempo={pace:.6f}", "-f", "f32le", "pipe:1"],
        input=samples.astype("<f4", copy=False).tobytes(), capture_output=True, check=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4")


def make_timeline():
    lines = []
    start = .045
    for first, stop, boundary in SCENES:
        clips = [load_voice(VOICES / f"{i+1:02d}.wav") for i in range(first, stop)]
        gap = .095
        available = max(1.0, boundary - start - gap * len(clips))
        pace = min(1.45, max(1.0, sum(map(len, clips)) / SR / available))
        for i, clip in enumerate(clips, first):
            actor, chunks = DIALOGUE[i]
            clip = fit_audio(clip, pace)
            end = start + len(clip) / SR
            lines.append(dict(id=f"{i+1:02d}", spk=actor, chunks=chunks,
                              start=start, end=end, audio=clip))
            start = end + gap
        start = max(start, boundary)
    return lines, start


def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))


def title(c, value, y, size, color=WHITE, *, x=540, width=950, display=True, zoom=1, tilt=0):
    font = "LuckiestGuy.ttf" if display and "₹" not in value else "Baloo2.ttf"
    style = dict(font=font,
                 fill=rgb(color), stroke=rgb(INK), sw=max(3, size//12) if display else 0, pad=7)
    _, actual, _, _ = text_surface(value, size, **style)
    paint_text(c, value, x, y, size, scale=min(zoom, width / actual), rot=tilt, **style)


def disk(c, x, y, r, color, alpha=1):
    c.arc(x, y, r, 0, math.tau)
    c.set_source_rgba(*hexc(color), alpha)
    c.fill()


def line(c, points, color, width=4, alpha=1):
    c.move_to(*points[0])
    for point in points[1:]:
        c.line_to(*point)
    c.set_source_rgba(*hexc(color), alpha)
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def box(c, x, y, w, h, color, fill="#22203A", radius=23):
    rrect(c, x+6, y+8, w, h, radius)
    c.set_source_rgba(*hexc(INK), .78)
    c.fill()
    rrect(c, x, y, w, h, radius)
    fill_stroke(c, hexc(fill), 4, hexc(color))


@lru_cache(maxsize=5)
def raster(path):
    with Image.open(path) as im:
        buffer = BytesIO()
        im.convert("RGBA").save(buffer, format="PNG")
    buffer.seek(0)
    return cairo.ImageSurface.create_from_png(buffer)


def image(c, surface, x, y, w, h):
    c.save()
    c.translate(x, y)
    c.scale(w / surface.get_width(), h / surface.get_height())
    c.set_source_surface(surface)
    c.paint()
    c.restore()


def logo(c, x=927, y=222, size=142):
    surface = raster(LOGO)
    scale = size / max(surface.get_width(), surface.get_height())
    w, h = surface.get_width()*scale, surface.get_height()*scale
    backlight(c, x, y, 112, hexc(GOLD), .24)
    image(c, surface, x-w/2, y-h/2, w, h)


def office(c, t, accent, brightness=.42):
    surface = raster(ART / "detective_office.jpg")
    scale = max(W / surface.get_width(), H / surface.get_height()) * 1.025
    w, h = surface.get_width()*scale, surface.get_height()*scale
    image(c, surface, (W-w)/2 + 8*math.sin(t*.43), (H-h)/2, w, h)
    c.set_source_rgba(.045, .028, .105, brightness)
    c.paint()
    backlight(c, 452, 780, 765, hexc(accent), .24)
    backlight(c, 882, 1040, 500, hexc("#6153D9"), .20)
    for i in range(14):
        x = (i*179 + 25*math.sin(t+i*2.3)) % W
        y = 240 + (i*97 - t*19) % 1170
        disk(c, x, y, 2+i%3, accent, .21 + .05*(i % 3))


def lower_grade(c, start=1320):
    g = cairo.LinearGradient(0, start, 0, 1750)
    g.add_color_stop_rgba(0, *hexc(INK), 0)
    g.add_color_stop_rgba(.6, *hexc(INK), .95)
    g.add_color_stop_rgba(1, *hexc(INK), 1)
    c.set_source(g)
    c.rectangle(0, start, W, H-start)
    c.fill()


def deerstalker(c, x, y, scale, twist=0):
    c.save()
    c.translate(x, y)
    c.rotate(twist)
    c.scale(scale, scale)
    ellipse(c, 86, -7, 57, 21)
    fill_stroke(c, hexc("#8C5A49"), 6, hexc(INK))
    c.move_to(-116, -9)
    c.curve_to(-107, -102, 29, -122, 111, -18)
    c.curve_to(64, 13, -35, 13, -116, -9)
    c.close_path()
    fill_stroke(c, hexc("#AF7757"), 7, hexc(INK))
    c.save()
    c.move_to(-107, -14)
    c.curve_to(-102, -101, 39, -115, 105, -19)
    c.curve_to(70, 8, -30, 8, -107, -14)
    c.close_path()
    c.clip()
    for j in range(-120, 171, 23):
        line(c, [(j-50,-105), (j+26,11)], "#784655", 4, .63)
        line(c, [(j+42,-98), (j-54,11)], GOLD, 3, .33)
    c.restore()
    ellipse(c, -54, -4, 93, 21)
    fill_stroke(c, hexc("#C1855B"), 6.5, hexc(INK))
    line(c, [(3,-83), (-12,-103), (18,-102), (5,-85)], "#714858", 7)
    c.restore()


def magnifier(c, x, y, scale, angle=.24):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(scale, scale)
    rrect(c, -15, 55, 30, 109, 14)
    fill_stroke(c, hexc("#8D4A56"), 6, hexc(INK))
    c.arc(0, 0, 68, 0, math.tau)
    c.set_source_rgba(*hexc(CYAN), .19)
    c.fill_preserve()
    c.set_source_rgb(*hexc(INK))
    c.set_line_width(18)
    c.stroke()
    c.arc(0, 0, 67, 0, math.tau)
    c.set_source_rgb(*hexc(GOLD))
    c.set_line_width(10)
    c.stroke()
    c.arc(0, 0, 48, math.pi*1.05, math.pi*1.55)
    c.set_source_rgba(*hexc(WHITE), .85)
    c.set_line_width(5)
    c.stroke()
    c.restore()


def dossier(c, label, x, y, scale, angle=0):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(scale, scale)
    box(c, -158, -99, 177, 67, "#FFDB86", "#AA674F", 15)
    box(c, -158, -61, 316, 160, "#FFE498", "#B47954", 19)
    rrect(c, -143, -48, 286, 132, 14)
    fill_stroke(c, hexc("#E9B26D"), 2, hexc("#7A4D52"))
    title(c, label, 14, 48, "#372034", x=0, width=255, display=False)
    c.restore()


def case_notebook(c, x, y, scale, elapsed):
    c.save()
    c.translate(x,y)
    c.rotate(-.13)
    c.scale(scale,scale)
    box(c,-144,-103,284,206,GOLD,"#4B3551",21)
    opening = ease_out(elapsed/.64)
    c.save()
    c.scale(1, max(.10, opening))
    box(c,-132,-95,260,181,"#FFDEA3","#E6B877",16)
    for j in range(5):
        line(c,[(-138,-70+j*31),(-111,-70+j*31)],"#5D3D54",9)
    title(c,"CASE 018",-5,62,"#472D41",x=7,width=212,display=False)
    line(c,[(-66,39),(77,39)],"#995B59",4,.60)
    c.restore()
    c.restore()


def price_tag(c, x, y, scale, angle=0, light=GOLD):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(scale, scale)
    backlight(c, 5, 5, 260, hexc(light), .63)
    c.move_to(-167, 0)
    c.line_to(-112, -75)
    c.line_to(134, -75)
    c.curve_to(158, -75, 160, -62, 160, -52)
    c.line_to(160, 55)
    c.curve_to(160, 70, 152, 74, 134, 74)
    c.line_to(-112, 74)
    c.close_path()
    fill_stroke(c, hexc("#FFDA62"), 8, hexc("#683F54"))
    disk(c, -116, 0, 10, "#7F4860")
    title(c, PRICE, 0, 119, "#352039", x=21, width=235, display=False)
    c.restore()


def check(c, x, y, color=MINT):
    disk(c, x, y, 24, color)
    line(c, [(x-10,y), (x-3,y+8), (x+12,y-9)], INK, 6)


def shape_panel(c, x, y, w, h, color):
    box(c, x, y, w, h, color, "#211E38", 29)
    line(c, [(x+28,y+74),(x+w-28,y+74)], color, 2, .35)


def detective_score(duration, ending):
    score = np.zeros(round(duration*SR), np.float32)
    rng = np.random.default_rng(18)
    grid = .335

    def place(sound, at):
        start = round(at*SR)
        if start >= len(score):
            return
        count = min(len(sound), len(score)-start)
        score[start:start+count] += sound[:count]

    bass = [45, None, 48, None, 51, 50, 48, None,
            45, None, 47, 48, 43, None, 40, 43]
    for beat in range(math.ceil(duration / grid)):
        at = beat*grid
        note = bass[beat % len(bass)] if at < ending else (48, 52, 55, 60)[beat%4]
        if note is not None:
            t = np.arange(round(.47*SR))/SR
            phase = t * (440*2**((note-69)/12)) * math.tau
            envelope = (1-np.exp(-t*280))*np.exp(-t*9.4)
            place((np.sin(phase)+.25*np.sin(2*phase)+.11*np.sin(3*phase))*.65*envelope, at)
        t = np.arange(round(.084*SR))/SR
        noise = rng.normal(0,.65,len(t))
        brush = np.diff(noise, prepend=0)*np.exp(-t*67)*.14
        place(brush, at + (.11 if beat%2 else .17))
    return score


class Reel018:
    def __init__(self):
        self.timeline, self.endcard = make_timeline()
        self.starts = [line["start"] for line in self.timeline]
        self.mixer = Mixer(self.timeline, self.endcard+3.15, ("nikki", "raju", "golu"))
        self.proofs = raster(ART / "delivery_proofs.png")

    def mix(self, path):
        cues = [(0,.02,sfx.siren,.28),(1,.06,sfx.pop,.30),
                (2,.11,sfx.whoosh,.36),(3,.15,sfx.stamp,.44),
                (4,.0,sfx.ding,.31),(6,.14,sfx.whoosh,.32),
                (7,.65,sfx.ding,.37),(8,.67,sfx.ding,.36),
                (10,.06,sfx.whoosh,.30),(11,.75,sfx.ding,.34),
                (13,.2,sfx.boing,.37),(14,.15,sfx.shock,.34),
                (15,.05,sfx.whoosh,.31),(16,.20,sfx.stamp,.52)]
        for i, delay, cue, gain in cues:
            self.mixer.add(cue(), self.starts[i]+delay, gain)
        self.mixer.add(sfx.sparkle(),self.endcard+.08,.5)
        self.mixer.render(path, music=detective_score(self.mixer.end+1,self.starts[15]),music_gain=.23)

    def actor(self, c, who, x, y, s, t, face, arms, look=(0,0), lean=0, hat=False):
        c.save()
        c.translate(x, y + 5*math.sin(t*5+x))
        c.rotate(lean)
        draw_character(c, who, 0, 0, s, mouth=self.mixer.mouth(who,t), expr=face,
                       arm=arms, look=look, t=t, blink=(t+x*.002)%3.6<.085)
        if hat:
            deerstalker(c, 0, -155*s, s)
        c.restore()

    def frame(self, t):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surface)
        if t >= self.endcard:
            self.finish(c, t, t-self.endcard)
            return surface
        i = max(0, bisect_right(self.starts, t)-1)
        u = max(0, t-self.starts[i])
        accent = RED if i<2 else GOLD if i<8 else MINT if i<12 else PINK if i<15 else GOLD
        office(c, t, accent, .52 if i<4 else .30)
        z = 1 + (.045 if i in (0,2,4,12,14,16) else .022)*ease_out(u/1.2)
        kick = math.sin(u*68)*max(0,1-u/.28)*11 if i==0 else 0
        c.save()
        c.translate(540+kick, 930)
        c.scale(z,z)
        c.translate(-540,-930)
        self.shot(c, i, t, u)
        c.restore()
        if i==0 or i==4:
            c.set_source_rgba(*hexc(accent), (.18 if i==0 else .27)*max(0,1-u/.28))
            c.paint()
        if i in (2,8,10,12,15) and u<.13:
            edge = 1400*(1-u/.13)
            c.move_to(0,0)
            c.line_to(edge,0)
            c.line_to(edge-310,H)
            c.line_to(0,H)
            c.close_path()
            c.set_source_rgba(*hexc(accent),.58*(1-u/.13))
            c.fill()
        lower_grade(c)
        vignette(c)
        logo(c)
        caption(c,self.timeline,t,cy=1508,size=60)
        return surface

    def shot(self, c, i, t, u):
        a = self.actor
        if i<2:
            title(c,"SCAM YA SACH?",389,104,WHITE)
            c.save()
            c.translate(691,735)
            c.rotate(.025)
            backlight(c,0,0,425,hexc(RED),.42+.17*math.sin(t*15))
            box(c,-274,-189,548,379,"#AA6077","#342344",33)
            box(c,-249,-159,498,301,RED,"#25162E",20)
            title(c,"PC GAMES FROM", -100,43,"#FFC1C5",x=0,width=410,display=False)
            title(c,PRICE,15,180,GOLD,x=0,width=431,display=False)
            disk(c,224,164,8,RED,.64+.3*math.sin(t*15))
            c.restore()
            a(c,"golu",790,1133,.85,t,"confused",("hip","phone"),(-1,-.30),.04)
            a(c,"nikki",306,1019,1.23,t,"shock",("head","head"),(.95,-.32),-.08)
            return
        if i<4:
            title(c,"DETECTIVE NIKKI",446,104,GOLD)
            a(c,"golu",762,998,.98,t,"happy",("hold","hip"),(-1,.04),.12)
            case_notebook(c,704,1241,.88,t-self.starts[2])
            a(c,"nikki",313,976,1.15,t,"doubt",("hip","hold"),(.83,-.1),-.10,hat=i==3)
            if i==2:
                drop = ease_out_back(u/.48)
                deerstalker(c, 295, 801-(1-drop)*485, 1.15, -.10-(1-drop)*.6)
            magnifier(c,574,1002+11*math.sin(t*4),1.08,-.26)
            return
        if i<6:
            title(c,"VERIFY KHUD KARO",408,97,GOLD)
            for x, y in ((132,578),(850,517)):
                disk(c,x,y,27,GOLD,.79)
                backlight(c,x,y,245,hexc(GOLD),.58)
            a(c,"golu",169,980,.64,t,"confused",("hip","down"),(.9,-.07),-.13)
            a(c,"raju",720,949,1.12,t,"smirk",("hip","hold"),(-.8,.05),.03)
            a(c,"nikki",358,1200,.88,t,"doubt",("hip","hold"),(.86,-.25),-.08,hat=True)
            dossier(c,"STORE FAQ",897,1307,.81,.12)
            return
        if i<8:
            self.registration(c,t-self.starts[6],checked=i==7)
            a(c,"raju",803,1198,.72,t,"smirk",("point","hip"),(-.9,-.20),.11)
            a(c,"nikki",283,1190,.78,t,"confused",("hip","hold"),(.87,-.27),-.10,hat=True)
            magnifier(c,502,1190+8*math.sin(t*5),.80,-.36)
            return
        if i<10:
            self.delivery(c,t,detail=i==9)
            a(c,"nikki",250,1241,.66,t,"happy",("hip","thumbs"),(.73,-.19),-.10,hat=True)
            a(c,"golu",779,1246,.79,t,"excited",("point","hip"),(-.77,-.19),.11)
            return
        if i<12:
            self.checklist(c,t-self.starts[10],i==11)
            a(c,"raju",761,1213,.73,t,"smirk",("point","hip"),(-1,-.13),.13)
            a(c,"nikki",284,1231,.80,t,"happy",("hip","thumbs"),(.89,-.15),-.09,hat=True)
            return
        if i<15:
            progress = ease_out((t-self.starts[13])/.62)
            title(c,"MERE LIYE BHI?" if i>=13 else "CASE KHATAM?",454,102,GOLD if i==14 else PINK)
            a(c,"golu",755,1068,.99,t,"shock" if i>=13 else "confused",
              ("head","shrug") if i>=13 else ("point","hip"),(-.97,-.04),.11)
            a(c,"nikki",325,1018,1.07,t,"laugh" if i>=13 else "smirk",
              ("hip","hold"),(.78,-.02),-.07,hat=i==12)
            if i>=13:
                gamepad(c,561,1143+110*(1-progress),.72,-.19,"#373153")
            if i==13 and u<.66:
                deerstalker(c,325+374*progress,846-305*math.sin(progress*1.8),1.05,-.08+1.4*progress)
            return
        self.url(c,501)
        a(c,"golu",816,1006,.87,t,"excited",("hip","cheer"),(-.7,.05),.14)
        a(c,"raju",249,1004,.86,t,"smirk",("thumbs","hip"),(.75,-.12),-.13)
        a(c,"nikki",548,1157,.94,t,"happy",("hip","hold"),(.58,.02),.025)
        gamepad(c,743,1252,.56,-.13,"#332D52")
        if i==16:
            self.stamp(c,760,u)
            confetti(c,t,self.starts[16]+.13,seed=18,n=53,dur=2.4)

    def registration(self,c,u,checked):
        title(c,"BUSINESS REGISTRATION",421,88,GOLD)
        shape_panel(c,94,566,892,435,GOLD)
        title(c,"SOURCE  ·  CHEAPPCGAMES.IN.NET/FAQ",603,38,GOLD,display=False)
        for j,(name,note) in enumerate((("GST","REGISTERED"),("UDYAM (MSME)","REGISTERED"))):
            y=727+j*139
            box(c,126,y-48,828,99,GOLD,"#332940",17)
            title(c,name,y,51,WHITE,x=340,width=363,display=False)
            title(c,note,y,42,MINT,x=716,width=237,display=False)
            if checked or u>1+j*.80:
                check(c,902,y)

    def delivery(self,c,t,detail):
        title(c,"DELIVERY PROOFS",408,90,MINT)
        title(c,"FROM THE CPGS HOMEPAGE",501,43,WHITE,display=False)
        box(c,100,576,880,514,MINT,"#142633",31)
        c.save()
        rrect(c,115,590,850,486,19)
        c.clip()
        phase = .5+.5*math.sin((t-self.starts[8])*.68)
        image(c,self.proofs,115-phase*9,589,850+phase*18,487+phase*10)
        if detail:
            c.save()
            rrect(c,142,884,795,162,19)
            c.clip()
            c.set_source_rgb(*hexc("#153B30"))
            c.paint()
            c.translate(115,872)
            c.scale(2.03,1.70)
            c.set_source_surface(self.proofs,-48,-401)
            c.paint()
            c.restore()
        c.restore()

    def checklist(self,c,u,done):
        title(c,"BEFORE YOU ORDER",418,97,GOLD)
        for j,text in enumerate(("GAME DETAILS","ACTIVATION PROCESS","CONDITIONS")):
            y=622+j*142
            box(c,123,y,834,108,MINT if done else CYAN,"#22233C",21)
            title(c,text,y+54,55,WHITE,x=551,width=670,display=False)
            if done or u>.55+j*.84:
                check(c,186,y+54)

    def url(self,c,y):
        box(c,95,y-60,890,120,GOLD,"#FFDA7D",29)
        title(c,"cheappcgames.in.net",y,78,"#30203B",display=False,width=815)

    def stamp(self,c,y,u):
        c.save()
        c.translate(540,y)
        scale = 1.0+.28*(1-ease_out(u/.24))
        c.scale(scale,scale)
        c.rotate(-.075)
        box(c,-357,-76,714,152,RED,"#431E36",22)
        title(c,"CASE CLOSED",0,111,"#FFA1A6",x=0,width=652)
        c.restore()

    def finish(self,c,t,u):
        office(c,t,GOLD,.57)
        title(c,"DON'T JUST BELIEVE.",386,84,WHITE)
        title(c,"VERIFY!",526,153,GOLD,zoom=.9+.1*ease_out_back(u/.34))
        box(c,112,635,856,112,GOLD,"#402541",23)
        title(c,f"PC GAMES FROM {PRICE}",693,71,GOLD,display=False)
        title(c,"GST & MSME REGISTERED",817,49,WHITE,display=False)
        title(c,"CUSTOMER DELIVERY PROOFS",882,49,MINT,display=False)
        title(c,"CHEAP PC GAMES STORE",995,57,WHITE,display=False)
        self.url(c,1116)
        self.actor(c,"golu",258,1415,.74,t,"excited",("cheer","hip"),(.7,-.12),-.12)
        self.actor(c,"raju",817,1415,.74,t,"smirk",("hip","thumbs"),(-.7,-.12),.11)
        self.actor(c,"nikki",535,1423,.82,t,"happy",("hip","hold"),(.2,-.08),-.025)
        gamepad(c,690,1554,.50,-.13,"#332D52")
        confetti(c,t,self.endcard+.08,seed=19,n=44,dur=3.05)
        lower_grade(c,1550)
        vignette(c)
        logo(c)


def cover(out):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surface)
    office(c,0,GOLD,.31)
    backlight(c,300,1010,494,hexc(RED),.41)
    backlight(c,580,1010,501,hexc("#9F5AFF"),.36)
    dossier(c,"CASE #018",235,242,.70,-.075)
    title(c,f"{PRICE} KA GAME?!",465,139,GOLD,width=956,tilt=-.025)
    title(c,"SCAM YA SACH?",619,99,WHITE,width=885,tilt=.015)
    draw_character(c,"golu",236,1083,.97,mouth=.7,expr="shock",
                   arm=("head","hold"),look=(.8,-.35),t=.43)
    draw_character(c,"raju",843,1092,.89,mouth=0,expr="smirk",
                   arm=("hold","hip"),look=(-.88,-.04),t=.57)
    dossier(c,"STORE FAQ",864,1341,.74,.13)
    c.save()
    c.translate(534,1196)
    c.rotate(-.06)
    draw_character(c,"nikki",0,0,1.27,mouth=0,expr="doubt",
                   arm=("hold","hip"),look=(-.75,-.24),t=.8)
    deerstalker(c,0,-196,1.27)
    magnifier(c,-330,174,1.48,.24)
    c.restore()
    price_tag(c,271,815,.94,-.15)
    lower_grade(c,1518)
    vignette(c)
    logo(c,919,245,149)
    surface.write_to_png(str(out))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--preview", action="store_true")
    modes.add_argument("--cover", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=ROOT/"out")
    args = parser.parse_args()
    font_dir = Path(os.environ.get("CPGS_FONT_DIR", draw.FONTS))
    draw.FONTS = str(font_dir)+os.sep
    required = [ART/"detective_office.jpg",LOGO,font_dir/"LuckiestGuy.ttf",font_dir/"Baloo2.ttf"]
    if not args.cover:
        required.extend([ART/"delivery_proofs.png",*(VOICES/f"{i:02d}.wav" for i in range(1,len(DIALOGUE)+1))])
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("Missing assets:\n  " + "\n  ".join(missing))
    out = args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.cover:
        cover(out/"reel018-thumbnail.png")
        return
    reel = Reel018()
    print("duration",reel.mixer.NF/FPS,"end card",round(reel.endcard,3),flush=True)
    print([(ln["id"],round(ln["start"],2),round(ln["end"],2)) for ln in reel.timeline],flush=True)
    if args.preview:
        for i,ln in enumerate(reel.timeline,1):
            t = ln["start"] + .64*(ln["end"]-ln["start"])
            reel.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        reel.frame(reel.endcard+.9).write_to_png(str(out/"shot-18.png"))
        return
    with TemporaryDirectory(prefix="reel018-",dir=out) as temp:
        wav = Path(temp)/"mix.wav"
        video = Path(temp)/"reel018-detective-nikki.mp4"
        reel.mix(str(wav))
        encode(reel.frame,reel.mixer.NF,str(wav),str(video))
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),
                        "-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
        video.replace(out/video.name)


if __name__ == "__main__":
    main()
