"""CPGS Reel 019 — Gaming Ka Courtroom."""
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
    H, W, confetti, draw_character, ease_out, ease_out_back, ellipse, fill_stroke,
    gamepad, genre_card, hexc, paint_text, rrect, shades, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, load_voice
import sfx

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/reel019"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel019"
URL = "cheappcgames.in.net"
PRICE = "₹100"
GOLD, WHITE, PINK, MINT, CYAN = "#FFD26A", "#FFF6EB", "#FF9BC0", "#9CFFCE", "#84E9FF"
RED, LILAC, INK = "#FF6579", "#C6ABFF", "#180F28"
DIALOGUE = [
    ("nikki", ("GOLU! TUM PAR *GAMING MEIN*", "HADH SE ZYADA PAISA *KHARCH*", "KARNE KA ILZAAM HAI!")),
    ("golu", ("MY LORD! MAIN *BEKASOOR HOON!*",)),
    ("nikki", ("SABOOT KE TAUR PAR", "TUMHARA *BANK BALANCE* PESH KIYA JAAYE!")),
    ("golu", ("MY LORD! WOH *CONFIDENTIAL* HAI!",)),
    ("raju", ("*OBJECTION,* MY LORD!",)),
    ("raju", ("GAMING KARNA *GUNAAH NAHI HAI!*", "LEKIN BINA *OPTIONS* DEKHE", "ZYADA PAISE KHARCH KARNA", "*SAMAJHDAARI* BHI NAHI HAI!")),
    ("raju", ("CHEAP PC GAMES STORE PE", "PC GAMES SIRF *₹100* SE", "START HOTE HAIN!")),
    ("raju", ("APNI FAVOURITE GAME *SEARCH* KARO", "AUR *BUDGET* KE HISAAB SE CHOOSE KARO!")),
    ("golu", ("MY LORD! YE LAWYER NAHI,", "*FARISHTA* HAI!")),
    ("nikki", ("COURT KO BUSINESS KE *PROOFS* CHAHIYE!",)),
    ("raju", ("*GST* REGISTERED!", "*MSME* REGISTERED!", "AUR WEBSITE PE CUSTOMERS KE", "*DELIVERY PROOFS* BHI AVAILABLE HAIN!")),
    ("raju", ("GAME KI *DETAILS* AUR", "*ACTIVATION CONDITIONS* BHI", "ORDER SE PEHLE CHECK KAR SAKTE HO!")),
    ("nikki", ("COURT KA *FAISLA* AA GAYA HAI!",)),
    ("nikki", ("GOLU KO GAMING JAARI RAKHNE KI", "*PERMISSION* DI JAATI HAI!")),
    ("golu", ("*JUSTICE FOR GAMERS!*",)),
    ("raju", ("TUM BHI *SMART GAMING* KARO!", "VISIT *CHEAPPCGAMES.IN.NET!*")),
    ("golu", ("*COURT ADJOURNED!*", "*GAMING STARTED!*")),
]
SCENES = ((0, 2, 4.35), (2, 4, 8.60), (4, 6, 14.25), (6, 9, 23.10),
          (9, 12, 33.65), (12, 15, 40.0), (15, 17, 46.0))
GENRES = (
    ("racing", "RACING", ("#326EAD", "#333065")),
    ("action", "ACTION", ("#BD486A", "#4D2359")),
    ("adventure", "ADVENTURE", ("#307F66", "#2B4660")),
    ("story", "STORY", ("#9C643B", "#56375B")),
)

def fit_audio(samples, pace):
    if pace <= 1.005:
        return samples
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
         "-i", "pipe:0", "-af", f"atempo={pace:.6f}", "-f", "f32le", "pipe:1"],
        input=samples.astype("<f4", copy=False).tobytes(), capture_output=True, check=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4")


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

def cached_layer(painter):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    painter(cairo.Context(surface))
    return surface


def paint_layer(c, surface, dx=0, dy=0):
    c.set_source_surface(surface, dx, dy)
    c.paint()


@lru_cache(maxsize=6)
def courtroom(mood):
    def paint(c):
        surface = raster(ART / "courtroom.jpg")
        scale = max(W/surface.get_width(), H/surface.get_height())*1.06
        width, height = surface.get_width()*scale, surface.get_height()*scale
        image(c, surface, (W-width)/2, (H-height)/2, width, height)
        opacity, tint = {
            "regular": (.28, "#221030"),
            "cold": (.47, "#261136"),
            "gold": (.23, "#361A31"),
            "green": (.30, "#132934"),
            "cover": (.18, "#231035"),
        }[mood]
        c.set_source_rgba(*hexc(tint),opacity)
        c.paint()
        backlight(c, 234, 790, 660, hexc(GOLD), .19)
        backlight(c, 840, 900, 750, hexc(MINT if mood=="green" else LILAC), .17)
    return cached_layer(paint)


@lru_cache(maxsize=1)
def stage_grade():
    def paint(c):
        top = cairo.LinearGradient(0, 0, 0, 335)
        top.add_color_stop_rgba(0, .046, .028, .09, .82)
        top.add_color_stop_rgba(1, .046, .028, .09, 0)
        c.set_source(top)
        c.rectangle(0,0,W,335)
        c.fill()
        floor = cairo.LinearGradient(0,1340,0,1850)
        floor.add_color_stop_rgba(0,*hexc(INK),0)
        floor.add_color_stop_rgba(.5,*hexc(INK),.86)
        floor.add_color_stop_rgba(1,*hexc(INK),1)
        c.set_source(floor)
        c.rectangle(0,1340,W,H-1340)
        c.fill()
    return cached_layer(paint)


@lru_cache(maxsize=1)
def arena():
    def paint(c):
        sky = cairo.LinearGradient(0,0,0,H)
        for offset,color in ((0,"#15112D"),(.54,"#392865"),(.67,"#18163C"),(1,"#111023")):
            sky.add_color_stop_rgb(offset,*hexc(color))
        c.set_source(sky)
        c.paint()
        backlight(c,540,890,662,hexc("#B22FD9"),.37)
        for j in range(-8,9):
            line(c,[(540+j*69,1190),(540+j*189,H)],"#8D77ED",3,.49)
        for y in (1200,1247,1311,1390,1501,1650,1830):
            line(c,[(0,y),(W,y)],"#834FBD",3,.50)
        for x in (70,1010):
            line(c,[(x,366),(x,910),(540+(x-540)*.81,1050)],CYAN,7,.83)
    return cached_layer(paint)


def polygon(c, points, color, border=None, width=5):
    c.move_to(*points[0])
    for point in points[1:]:
        c.line_to(*point)
    c.close_path()
    if border:
        fill_stroke(c,hexc(color),width,hexc(border))
    else:
        c.set_source_rgb(*hexc(color))
        c.fill()


def wood_panel(c,x,y,w,h,label):
    rrect(c,x-12,y-9,w+24,37,12)
    fill_stroke(c,hexc("#A36A53"),5,hexc("#3B2032"))
    rrect(c,x,y+22,w,h,11)
    fill_stroke(c,hexc("#51304A"),6,hexc("#2B192C"))
    rrect(c,x+17,y+40,w-34,h-38,10)
    fill_stroke(c,hexc("#6B3C48"),3,hexc("#94605D"))
    for offset in (47,62,73):
        line(c,[(x+36,y+h-offset),(x+w-36,y+h-offset)],"#CD8E61",2,.21)
    title(c,label,y+80,34,GOLD,x=x+w/2,width=w-42,display=False)


def gavel(c,x,y,s,angle):
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(s,s)
    box(c,-15,12,30,130,"#BA865B","#784B48",12)
    box(c,-62,-32,124,66,"#DC9D6C","#995A4D",14)
    for q in (-55,38):
        rrect(c,q,-35,17,72,7)
        fill_stroke(c,hexc("#C18057"),3,hexc("#5B3344"))
    c.restore()


def gavel_hit(c,t,at,x,y):
    lag=t-at
    approach=max(0,min(1,(lag+.30)/.30))
    recoil=ease_out(max(0,lag)/.26)
    angle=-.37+1.82*approach-.94*recoil
    gavel(c,x-57+57*approach,y-106+106*approach-37*recoil,1.05,angle)
    if 0<=lag<.22:
        for j in range(6):
            a=j*math.pi/5
            distance=38+190*lag
            dx,dy=math.cos(a),-math.sin(a)
            line(c,[(x+dx*distance,y+dy*distance),
                    (x+dx*(distance+35),y+dy*(distance+35))],GOLD,6,1-lag/.22)


def coat(c,scale):
    c.save()
    c.scale(scale,scale)
    polygon(c,[(-155,161),(-117,137),(-74,205),(-111,274),(-62,355),
               (-100,595),(-192,595),(-174,260)],"#2B2645","#181525")
    polygon(c,[(155,161),(117,137),(74,205),(111,274),(62,355),
               (100,595),(192,595),(174,260)],"#2B2645","#181525")
    line(c,[(-121,159),(-80,213),(-110,273),(-66,345)],"#8D81A9",3,.85)
    line(c,[(121,159),(80,213),(110,273),(66,345)],"#8D81A9",3,.85)
    c.restore()


def bank_screen(c,x,y,scale,t):
    c.save()
    c.translate(x,y)
    c.scale(scale,scale)
    box(c,-365,-163,730,326,LILAC,"#262147",29)
    title(c,"BANK BALANCE", -94,60,WHITE,x=0,width=633)
    rrect(c,-252,-39,504,103,14)
    fill_stroke(c,hexc("#0D0C20"),3,hexc("#6D6082"))
    for j in range(7):
        disk(c,-141+j*47,12,10,LILAC,.68+.28*math.sin(t*5-j*.4))
    title(c,"CONFIDENTIAL  ·  FICTIONAL DISPLAY",114,32,RED,x=0,width=658,display=False)
    c.restore()


def shopping_cart(c,x,y):
    polygon(c,[(x-116,y-69),(x+153,y-69),(x+99,y+62),(x-84,y+62)],
            "#493651",GOLD,5)
    line(c,[(x-161,y-114),(x-129,y-114),(x-89,y+68),(x+128,y+68)],WHITE,9)
    for a in (-58,94):
        disk(c,x+a,y+108,21,"#312742")
        disk(c,x+a,y+108,9,LILAC)
    for i in range(4):
        xx=x-65+48*i
        line(c,[(xx,y-63),(xx,y+56)],GOLD,3,.35)
    for sign in (-1,1):
        line(c,[(x+sign*92,y-107),(x-sign*92,y+74)],INK,32,.85)
        line(c,[(x+sign*92,y-107),(x-sign*92,y+74)],RED,20)


def briefcase(c,x,y,s,opening):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    lift=112*ease_out(opening)
    box(c,-262,-83-lift,524,139,GOLD,"#673B4B",28)
    box(c,-75,-126-lift,150,57,GOLD,"#3E2635",20)
    box(c,-269,-43,538,102,"#D99760","#583246",27)
    for xx in (-172,172):
        box(c,xx-17,-8,34,38,GOLD,"#CAA04B",9)
    c.restore()


def tick(c,x,y,color=MINT):
    disk(c,x,y,22,color)
    line(c,[(x-10,y),(x-3,y+8),(x+12,y-8)],INK,5)


def quote_excerpt(c,surface,x,y,w,h,scroll=0):
    c.save()
    rrect(c,x,y,w,h,17)
    c.clip()
    scale=w/surface.get_width()
    image(c,surface,x,y-scroll,w,surface.get_height()*scale)
    c.restore()


def gavel_track():
    t=np.arange(int(SR*.43))/SR
    rng=np.random.default_rng(19)
    resonance=np.sin(math.tau*(170*t-62*t*t))*np.exp(-t*25)
    initial=rng.uniform(-1,1,len(t))*np.exp(-t*155)
    return (.73*resonance+.60*initial).astype(np.float32)


def court_score(duration, verdict):
    track=np.zeros(round(duration*SR),np.float32)
    rng=np.random.default_rng(19)
    beat=.31
    tense=(43,None,50,None,46,48,50,None,43,None,51,50,40,None,46,48)
    release=(48,55,60,64,55,62,65,67)
    for i in range(math.ceil(duration/beat)):
        at=i*beat
        note=tense[i%len(tense)] if at<verdict else release[i%len(release)]
        begin=round(at*SR)
        n=min(round(.41*SR),len(track)-begin)
        t=np.arange(n)/SR
        if note is not None:
            wave=t*(440*2**((note-69)/12))*math.tau
            pluck=(1-np.exp(-t*190))*np.exp(-t*(10 if at<verdict else 8))
            track[begin:begin+n]+=pluck*(.63*np.sin(wave)+.19*np.sin(2*wave))
        tap=np.diff(rng.normal(0,.18,n),prepend=0)*np.exp(-t*62)
        track[begin:begin+n]+=tap*.25
    return track


def make_timeline():
    timeline=[]
    start=.045
    for first, stop, boundary in SCENES:
        clips=[load_voice(VOICES/f"{i+1:02d}.wav") for i in range(first,stop)]
        gap=.10
        available=max(1,boundary-start-(stop-first)*gap)
        pace=min(1.26,max(1.0,sum(map(len,clips))/SR/available))
        for i,clip in enumerate(clips,first):
            actor,chunks=DIALOGUE[i]
            clip=fit_audio(clip,pace)
            end=start+len(clip)/SR
            timeline.append(dict(spk=actor,start=start,end=end,chunks=chunks,audio=clip))
            start=end+gap
        start=max(start,boundary)
    return timeline,start


def srt_timestamp(seconds):
    whole,milliseconds=divmod(round(seconds*1000),1000)
    minutes,second=divmod(whole,60)
    hour,minute=divmod(minutes,60)
    return f"{hour:02d}:{minute:02d}:{second:02d},{milliseconds:03d}"


def save_srt(reel,path):
    cues=[]
    for line_info in reel.timeline:
        chunks=[chunk.replace("*","") for chunk in line_info["chunks"]]
        length=sum(len(chunk)+4 for chunk in chunks)
        at=line_info["start"]
        for chunk in chunks:
            end=at+(line_info["end"]-line_info["start"])*(len(chunk)+4)/length
            cues.append((at,end,chunk))
            at=end
    cues.append((reel.endcard,reel.mixer.NF/FPS,f"PC GAMES FROM {PRICE}\n{URL}"))
    lines=[f"{i}\n{srt_timestamp(a)} --> {srt_timestamp(b)}\n{label}\n"
           for i,(a,b,label) in enumerate(cues,1)]
    path.write_text("\n".join(lines),encoding="utf-8")


class CourtroomReel:
    def __init__(self):
        self.timeline,self.endcard=make_timeline()
        self.starts=[entry["start"] for entry in self.timeline]
        self.mixer=Mixer(self.timeline,self.endcard+3.1,("nikki","raju","golu"))
        self.proof=raster(ART/"delivery_proofs.png")
        self.shop=raster(ART/"shop.jpg")
        self.price_at=self.starts[6]+.46*(self.timeline[6]["end"]-self.starts[6])
        self.verdict_at=self.starts[14]-.07

    def mix(self,path):
        cues=[
            (0,.00,gavel_track,.95),(1,.11,sfx.boom,.26),(2,.20,sfx.ticks,.22),
            (3,.10,sfx.shock,.34),(4,.00,sfx.boom,.62),(4,.08,sfx.whoosh,.38),
            (6,.05,sfx.riser,.32),(7,.26,sfx.ding,.30),(8,.24,sfx.sparkle,.39),
            (9,.1,sfx.stamp,.32),(10,.15,sfx.ding,.27),(11,.11,sfx.whoosh,.31),
            (12,.14,sfx.ticks,.20),(14,.12,sfx.sparkle,.51),(15,.01,sfx.whoosh,.43),
            (16,.22,sfx.stamp,.37),
        ]
        for index,delay,fn,gain in cues:
            self.mixer.add(fn(),self.starts[index]+delay,gain)
        self.mixer.add(sfx.chaching(),self.price_at,.49)
        self.mixer.add(gavel_track(),self.verdict_at,.93)
        self.mixer.render(path,music=court_score(self.mixer.end+1,self.verdict_at),music_gain=.245)

    def actor(self,c,name,x,y,scale,t,expr,arms,look=(0,0),lean=0,lawyer=False):
        c.save()
        c.translate(x,y+4*math.sin(4.7*t+x))
        c.rotate(lean)
        draw_character(c,name,0,0,scale,mouth=self.mixer.mouth(name,t),expr=expr,
                       arm=arms,look=look,t=t,blink=(t+x*.0013)%3.55<.085)
        if lawyer:
            coat(c,scale)
        c.restore()

    def frame(self,t):
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        c=cairo.Context(surface)
        if t>=self.endcard:
            self.finish(c,t)
            return surface
        i=max(0,bisect_right(self.starts,t)-1)
        u=max(0,t-self.starts[i])
        mood="cold" if i in (2,3,5,9,12) else "gold" if 6<=i<9 else "green" if i>=14 else "regular"
        if i>=15:
            paint_layer(c,arena())
        else:
            paint_layer(c,courtroom(mood),0,0)
        c.save()
        punch=(.08 if i in (1,3,4,14) else .024)*ease_out(u/.48)
        kick=0
        for impact in (self.starts[0],self.verdict_at):
            age=t-impact
            if 0<=age<.23:
                kick+=15*math.sin(81*age)*(1-age/.23)
        c.translate(540+kick,975)
        c.scale(1+punch,1+punch)
        c.translate(-540,-975)
        self.shot(c,i,t,u)
        c.restore()
        if i in (4,6,9,12,15) and u<.20:
            sweep=1-ease_out(u/.20)
            polygon(c,[(0,0),(1360*sweep,0),(1360*sweep-360,H),(0,H)],
                    "#AA83FC" if i in (4,15) else "#D9A06A")
        paint_layer(c,stage_grade())
        if t>=.82:
            logo(c,x=921,y=223,size=138)
        caption(c,self.timeline,t,cy=1510,size=60)
        return surface

    def shot(self,c,i,t,u):
        a=self.actor
        if i==0:
            self.opening_headline(c)
            a(c,"golu",249,1129,.96,t,"shock",("head","hip"),(.87,-.26),-.10)
            a(c,"nikki",742,936,1.19,t,"doubt",("hold","hip"),(-.90,.04),.05)
            wood_panel(c,61,1321,387,166,"WITNESS")
            wood_panel(c,502,1215,502,169,"JUDGE NIKKI")
            gavel_hit(c,t,self.starts[0],577,1221)
            return
        if i==1:
            self.opening_headline(c)
            a(c,"nikki",842,1032,.68,t,"doubt",("hip","hip"),(-.9,.02),.09)
            a(c,"golu",449,1050,1.48,t,"shock",("head","head"),(.70,-.08),-.065)
            wood_panel(c,157,1338,579,168,"WITNESS")
            return
        if i<=3:
            title(c,"PESH KIYA JAAYE!",409,100,LILAC)
            bank_screen(c,540,779,1.08,t)
            if i==2:
                a(c,"golu",252,1230,.79,t,"confused",("hip","head"),(.94,-.29),-.13)
                a(c,"nikki",820,1131,.90,t,"doubt",("point","hip"),(-.94,.15),.08)
                wood_panel(c,622,1330,365,173,"JUDGE NIKKI")
            else:
                a(c,"golu",527,1196,1.24,t,"shock",("up","up"),(.4,-.26),-.025)
                for j in range(3):
                    height=(u*64+j*27)%101
                    x=699+13*j
                    ellipse(c,x,1108+height,11,20)
                    fill_stroke(c,hexc(CYAN),2,hexc("#50568B"))
            return
        if i==4:
            c.save()
            effect=cairo.RadialGradient(546,856,40,546,856,990)
            effect.add_color_stop_rgba(0,*hexc("#7D46D9"),.83)
            effect.add_color_stop_rgba(1,*hexc("#211039"),.22)
            c.set_source(effect)
            c.paint()
            for j in range(13):
                theta=(j/13)*math.tau
                points=[(545,882)]+[(545+1170*math.cos(v),882+1170*math.sin(v))
                                    for v in (theta,theta+.20)]
                polygon(c,points,"#69409E")
            c.restore()
            entry=ease_out(u/.39)
            for j in (-1,1):
                door_x=540+j*278*entry
                door_w=217*(1-.58*entry)
                box(c,door_x-door_w/2,669,door_w,542,GOLD,"#58324B",19)
                line(c,[(door_x,731),(door_x,1145)],"#B68268",4,.55)
                disk(c,door_x-j*door_w*.26,1001,8,GOLD)
            title(c,"OBJECTION!",451,149,GOLD,zoom=.77+.23*ease_out_back(u/.28),tilt=-.042)
            a(c,"raju",570-458*(1-entry),987,1.43,t,"smirk",("hip","point"),(.63,-.11),.025,True)
            line(c,[(89,1154),(172,1154)],LILAC,7,.67)
            line(c,[(57,1185),(189,1185)],LILAC,5,.69)
            return
        if i==5:
            title(c,"PEHLE OPTIONS DEKHO",416,94,LILAC)
            shopping_cart(c,730,773)
            a(c,"golu",814,1191,.80,t,"confused",("hip","shrug"),(-.86,-.26),.11)
            a(c,"raju",302,1044,1.10,t,"smirk",("hip","hold"),(.81,-.2),-.08,True)
            return
        if i<=8:
            self.offer(c,i,t)
            return
        if i<=11:
            self.trust(c,i,t,u)
            return
        if i<=14:
            self.verdict(c,i,t,u)
            return
        self.cta(c,i,t,u)

    def opening_headline(self,c):
        title(c,"GAMING MEIN",368,103,WHITE)
        title(c,"OVERSPENDING?!",487,116,GOLD,tilt=-.021)

    def offer(self,c,i,t):
        a=self.actor
        if i==6:
            elapsed=t-self.price_at
            title(c,"EXHIBIT A",386,79,WHITE)
            if elapsed>=-.10:
                scale=.67+.33*ease_out_back((elapsed+.10)/.37)
                backlight(c,540,725,524,hexc(GOLD),.45)
                title(c,"PC GAMES FROM",560,83,GOLD)
                title(c,PRICE,747,222,GOLD,zoom=scale)
                for j in range(17):
                    p=(elapsed*.28+j*.09)%1
                    x=540+math.cos(j*2.423)*(76+p*388)
                    y=931-p*451
                    star(c,x,y,(9+j%8)*(1-p)+2,n=4)
                    c.set_source_rgba(*hexc(GOLD),.64*(1-p))
                    c.fill()
            a(c,"raju",281,1052,1.04,t,"smirk",("hip","hold"),(.86,-.25),-.10,True)
            a(c,"golu",809,1110,.99,t,"excited",("hip","head"),(-.82,-.27),.10)
            briefcase(c,542,1225,.64,(elapsed+.18)/.43)
            return
        title(c,"FAVOURITE GAME DHUNDO" if i==7 else "YE LAWYER FARISHTA HAI!",
              397,89,GOLD if i==7 else PINK)
        for j,(kind,label,colors) in enumerate(GENRES):
            age=t-self.starts[7]-.105*j
            pop=max(.04,ease_out_back(age/.42))
            genre_card(c,kind,label,202+225*j,730+(1-pop)*79,.52*pop,t,colors)
        if i==8:
            c.save()
            c.translate(286,869)
            c.rotate(-.105)
            ellipse(c,0,0,116,34)
            c.set_source_rgb(*hexc(GOLD))
            c.set_line_width(10)
            c.stroke()
            c.restore()
        a(c,"raju",285,1077,1.05,t,"smirk",("hip","hold"),(.83,-.17),-.085,True)
        a(c,"golu",801,1073,1.09,t,"excited",("head","cheer"),(-.86,-.12),.10)

    def trust(self,c,i,t,u):
        a=self.actor
        if i<=10 and (i==9 or u<2.55):
            title(c,"COURT KO PROOFS CHAHIYE",409,85,GOLD)
            box(c,115,554,850,449,LILAC,"#251E39",30)
            title(c,"BUSINESS REGISTRATION · STORE FAQ",609,41,GOLD,display=False)
            for j,label in enumerate(("GST REGISTERED","UDYAM (MSME) REGISTERED")):
                y=740+j*140
                box(c,143,y-51,794,104,GOLD,"#3A2B47",18)
                title(c,label,y,54,WHITE,x=506,width=671,display=False)
                if i==10 and u>.22+j*.74:
                    tick(c,883,y)
        elif i==10:
            title(c,"CUSTOMER DELIVERY PROOFS",409,82,MINT)
            box(c,99,548,882,537,MINT,"#141D2E",30)
            quote_excerpt(c,self.proof,117,566,846,469,scroll=ease_out((u-2.55)/1.5)*11)
            c.save()
            rrect(c,142,889,794,146,12)
            c.clip()
            c.translate(110,872)
            c.scale(2.03,1.71)
            c.set_source_surface(self.proof,-48,-400)
            c.paint()
            c.restore()
            title(c,"SOURCE · CPGS HOMEPAGE",1058,32,MINT,display=False)
        else:
            title(c,"CHECK BEFORE YOU ORDER",409,89,CYAN)
            box(c,103,553,874,495,CYAN,"#26223D",31)
            title(c,"GRAND THEFT AUTO IV · WINDOWS",614,42,GOLD,display=False)
            for j,label in enumerate(("Account-based offline activation",
                                      "Login and setup instructions",
                                      "Single-player after setup")):
                y=716+j*104
                box(c,130,y-37,820,74,LILAC,"#322645",17)
                tick(c,179,y,CYAN)
                title(c,label,y,43,WHITE,x=566,width=715,display=False)
            title(c,"SOURCE · CPGS PRODUCT LISTING",1018,32,CYAN,display=False)
        a(c,"nikki",283,1216,.89,t,"doubt" if i<=10 else "smirk",
          ("hip","hold"),(.93,-.20),-.09)
        a(c,"raju",803,1197,.83,t,"smirk",("hold","hip"),(-.93,-.17),.10,True)
        wood_panel(c,80,1360,436,139,"JUDGE NIKKI")

    def verdict(self,c,i,t,u):
        a=self.actor
        if i==14:
            stamp_y=449+54*(1-ease_out(u/.25))
            box(c,91,stamp_y-64,898,124,MINT,"#27364B",23)
            title(c,"JUSTICE FOR GAMERS!",stamp_y,105,MINT,width=846,
                  zoom=.75+.25*ease_out_back(u/.28))
        else:
            title(c,"COURT KA FAISLA",421,108,GOLD)
        bounce=abs(math.sin(u*7.1))*96*math.exp(-u*.52) if i==14 else 0
        a(c,"raju",142,1117,.73,t,"smirk",("hip","thumbs"),(.88,-.12),-.09,True)
        a(c,"nikki",771,949,1.14,t,"happy" if i==14 else "doubt",
          ("hold","hip"),(-.87,-.06),.036)
        a(c,"golu",401,1090-bounce,1.10,t,"excited" if i==14 else "confused",
          ("cheer","head") if i==14 else ("head","hip"),(.70,-.16),-.05)
        wood_panel(c,519,1223,487,184,"JUDGE NIKKI")
        if t<self.verdict_at-.3:
            gavel(c,635,1080,1.04,-.84)
        else:
            gavel_hit(c,t,self.verdict_at,619,1241)
        if i==14:
            confetti(c,t,self.verdict_at+.04,seed=19,n=81,dur=2.9)

    def cta(self,c,i,t,u):
        a=self.actor
        website(c,457)
        if i==15:
            box(c,203,560,674,344,CYAN,"#171832",32)
            quote_excerpt(c,self.shop,219,576,642,309)
        else:
            title(c,"COURT ADJOURNED!",679,95,PINK)
            title(c,"GAMING STARTED!",800,117,GOLD)
            confetti(c,t,self.starts[16]+.08,seed=53,n=55,dur=2.5)
        a(c,"raju",183,1100,.88,t,"smirk",("thumbs","hip"),(.85,-.06),-.09)
        a(c,"nikki",878,1123,.82,t,"happy",("hip","cheer"),(-.80,-.12),.10)
        a(c,"golu",542,1213,1.06,t,"excited",("pad","pad"),(.10,-.10),-.015)
        shades(c,542,1197,1.06)
        gamepad(c,542,1394,.93,-.06,"#41365F")

    def finish(self,c,t):
        paint_layer(c,arena())
        u=t-self.endcard
        for j in range(21):
            x=(j*181+27*math.sin(t+j*1.9))%W
            y=210+(j*123-t*24)%1370
            disk(c,x,y,2+j%4,GOLD,.22+.10*(j%3))
        paint_layer(c,stage_grade())
        title(c,"JUSTICE FOR",417,117,WHITE,zoom=.91+.09*ease_out_back(u/.33))
        title(c,"YOUR WALLET!",565,136,GOLD)
        box(c,108,691,864,131,GOLD,"#472E59",28)
        title(c,f"PC GAMES FROM {PRICE}",758,76,GOLD,display=False)
        title(c,"GST & MSME REGISTERED",924,49,MINT,display=False)
        title(c,"CHEAP PC GAMES STORE",1056,58,WHITE,display=False)
        website(c,1193)
        logo(c,x=921,y=223,size=138)


def website(c,y):
    box(c,93,y-62,894,124,GOLD,"#FFDC80",28)
    title(c,URL,y,76,"#342039",width=836,display=False)


def cover(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    c=cairo.Context(surface)
    paint_layer(c,courtroom("cover"))
    backlight(c,549,988,568,hexc(GOLD),.34)
    backlight(c,893,901,397,hexc("#BA61FC"),.34)
    paint_layer(c,stage_grade())
    title(c,"GAMING KARNA",405,123,WHITE,tilt=-.013)
    title(c,"GUNAAH HAI?!",543,136,GOLD,tilt=-.021)
    title(c,"GOLU IN COURT!",685,79,PINK,tilt=.016)
    draw_character(c,"nikki",253,1005,.87,mouth=0,expr="doubt",look=(.85,-.07),
                   arm=("hip","hold"),t=.46)
    wood_panel(c,76,1183,350,245,"JUDGE NIKKI")
    gavel(c,143,1164,.82,-.77)
    c.save()
    c.translate(834,1065)
    c.rotate(.07)
    draw_character(c,"raju",0,0,.89,mouth=0,expr="smirk",look=(-.88,-.10),
                   arm=("hip","hold"),t=.43)
    coat(c,.89)
    c.restore()
    c.save()
    c.translate(526,1104)
    c.rotate(-.06)
    draw_character(c,"golu",0,0,1.28,mouth=.77,expr="shock",look=(.62,-.32),
                   arm=("head","head"),t=.48)
    c.restore()
    wood_panel(c,296,1361,463,175,"WITNESS")
    paint_layer(c,stage_grade())
    backlight(c,540,1534,460,hexc(GOLD),.33)
    box(c,109,1467,862,126,GOLD,"#FFD365",30)
    title(c,f"GAMES FROM {PRICE}",1534,85,"#352038",width=809,display=False)
    box(c,227,1627,626,67,LILAC,"#221A35",19)
    title(c,"GST & MSME REGISTERED",1660,41,WHITE,display=False,width=584)
    logo(c,x=921,y=254,size=140)
    surface.write_to_png(str(path))


def encode_video(reel,wav_path,video_path):
    command=[
        "ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","bgra","-s",f"{W}x{H}",
        "-r",str(FPS),"-i","-","-i",str(wav_path),"-c:v","libx264","-preset","veryfast",
        "-crf","19","-profile:v","high","-pix_fmt","yuv420p","-g","60","-maxrate","6M",
        "-bufsize","12M","-c:a","aac","-ar","44100","-ac","2","-b:a","160k",
        "-af","loudnorm=I=-14:TP=-1.5:LRA=11","-movflags","+faststart","-shortest",str(video_path),
    ]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
        for i in range(reel.mixer.NF):
            encoder.stdin.write(reel.frame(i/FPS).get_data())
            if i%300==0:
                print(f"frame {i} / {reel.mixer.NF}",flush=True)
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError(f"ffmpeg exited with status {encoder.returncode}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--audio-review",action="store_true")
    mode.add_argument("--cover",action="store_true")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"out")
    args=parser.parse_args()
    fonts=Path(os.environ.get("CPGS_FONT_DIR",draw.FONTS))
    draw.FONTS=str(fonts)+os.sep
    required=[fonts/"LuckiestGuy.ttf",fonts/"Baloo2.ttf",LOGO,ART/"courtroom.jpg"]
    if not args.cover:
        required.extend([ART/"delivery_proofs.png",ART/"shop.jpg",
                         *(VOICES/f"{i:02d}.wav" for i in range(1,len(DIALOGUE)+1))])
    missing=[str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing inputs:\n  "+"\n  ".join(missing))
    out=args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.cover:
        cover(out/"reel019_thumbnail.png")
        return
    reel=CourtroomReel()
    print(f"duration {reel.mixer.NF/FPS:.3f}, end card {reel.endcard:.3f}",flush=True)
    print([(i+1,round(entry["start"],2),round(entry["end"],2))
           for i,entry in enumerate(reel.timeline)],flush=True)
    if args.preview:
        times=[entry["start"]+.62*(entry["end"]-entry["start"]) for entry in reel.timeline]
        times.extend([0,reel.starts[4]+.21,reel.starts[10]+2.85,reel.verdict_at+.1,reel.endcard+.82])
        for i,t in enumerate(times,1):
            reel.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        cover(out/"reel019_thumbnail.png")
        return
    if args.audio_review:
        reel.mix(str(out/"mix_review.wav"))
        return
    with TemporaryDirectory(prefix="render-reel019-",dir=out) as temp:
        wav_path=Path(temp)/"mix.wav"
        video_path=Path(temp)/"reel019.mp4"
        reel.mix(str(wav_path))
        encode_video(reel,wav_path,video_path)
        subprocess.run(["ffmpeg","-hide_banner","-v","error","-xerror","-i",str(video_path),
                        "-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
        video_path.replace(out/video_path.name)
    cover(out/"reel019_thumbnail.png")
    save_srt(reel,out/"reel019.srt")


if __name__=="__main__":
    main()
