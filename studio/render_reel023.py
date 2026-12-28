"""CPGS Reel 023 — Gaming Ka Report Card."""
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
    H, W, draw_character, ease_out, ease_out_back, ellipse, fill_stroke,
    genre_icon, hexc, paint_text, rrect, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, load_voice
import sfx

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/reel023"
LOGO = ART / "cpgs-logo.png"
VOICES = ROOT / "audio/reel023"
NAME = "reel023_gaming_ka_report_card"
URL, PRICE = "cheappcgames.in.net", "₹100"
GOLD, WHITE, RED, PINK = "#FFDD74", "#FFF8EE", "#FF6A66", "#FF9FCE"
MINT, CYAN, LILAC, INK = "#9CF6CC", "#68E8FF", "#C6AFFC", "#14102A"
DIALOGUE = [
    ("nikki", ("GOLU! TERA *2026 KA*", "GAMING REPORT CARD AA GAYA!")),
    ("nikki", ("WISHLIST MEIN *47 GAMES*…", "AUR KHELA SIRF *EK?!*", "WOH BHI *FREE WALA!*")),
    ("golu", ("*SALE KA WAIT* KAR RAHA THA YAAR!",)),
    ("nikki", ("BHAI, TERI *WISHLIST* NAHI…", "*WAITING LIST* HAI!")),
    ("raju", ("IS BAAR *RESOLUTION* BADAL.", "GAMES SIRF WISHLIST MEIN NAHI,", "*KHEL BHI!*")),
    ("raju", ("*CHEAP PC GAMES STORE* PE", "PC GAMES SHURU HOTE HAIN", "SIRF *₹100* SE!")),
    ("golu", ("*₹100?!* BHAI, YE TOH MUJHE", "PEHLE BATANA THA!")),
    ("nikki", ("*ITNA SASTA?*", "PAYMENT SE PEHLE *PROOF DIKHAO!*")),
    ("raju", ("*GST REGISTERED,*", "*UDYAM* YAANI *MSME REGISTERED,*", "*2,000 SE ZYADA* CUSTOMERS!", "DELIVERY KE *WHATSAPP PROOFS*", "BHI WEBSITE PE HAIN.")),
    ("raju", ("APNE *PC KE HISAAB SE* GAME CHOOSE KAR,", "AUR *PLAN, ACTIVATION DETAILS* CHECK KAR!")),
    ("nikki", ("GOLU! AB WISHLIST MEIN", "*48 GAMES* HO GAYE!")),
    ("golu", ("BAS YE *LAST WALA* THA!",)),
    ("raju", ("APNI *WISHLIST* CHECK KARO!", "*LINK BIO MEIN* HAI.")),
]
REACTION_GAPS = {1: .22, 3: .19, 10: .24}
NORMAL_GAP = .09
END_HOLD = 2.9

def fit_audio(samples, pace):
    if abs(pace-1.0) <= .005:
        return samples
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
         "-i", "pipe:0", "-af", f"atempo={pace:.6f}", "-f", "f32le", "pipe:1"],
        input=samples.astype("<f4", copy=False).tobytes(), capture_output=True, check=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4")


def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))


def title(c, value, y, size, color=WHITE, *, x=520, width=890, display=True, zoom=1, tilt=0, font=None):
    font = font or ("LuckiestGuy.ttf" if display and "₹" not in value else "Baloo2.ttf")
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
    cues.append((reel.endcard,reel.mixer.NF/FPS,f"PC GAMES {PRICE} SE*\n{URL}"))
    lines=[f"{i}\n{srt_timestamp(a)} --> {srt_timestamp(b)}\n{label}\n"
           for i,(a,b,label) in enumerate(cues,1)]
    path.write_text("\n".join(lines),encoding="utf-8")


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


def flat(c,x,y,w,h,r,color):
    rrect(c,x,y,w,h,r)
    c.set_source_rgb(*hexc(color))
    c.fill()


def phone(c,x,y,w,h,outline=CYAN):
    box(c,x,y,w,h,outline,"#192033",28)
    flat(c,x+11,y+13,w-22,h-26,21,"#101015")
    flat(c,x+w*.41,y+8,w*.18,8,5,"#536579")


def card_fit(c,surface,x,y,w,h):
    scale=min(w/surface.get_width(),h/surface.get_height())
    width,height=surface.get_width()*scale,surface.get_height()*scale
    image(c,surface,x+(w-width)/2,y+(h-height)/2,width,height)


def evidence_screen(c,surface,x,y,w,max_h,color):
    height=min(max_h,w*surface.get_height()/surface.get_width())
    box(c,x-10,y-10,w+20,height+20,color,"#191D32",23)
    c.save()
    rrect(c,x,y,w,height,13)
    c.clip()
    full=w*surface.get_height()/surface.get_width()
    image(c,surface,x,y,w,full)
    c.restore()
    return height


def tick(c,x,y):
    disk(c,x,y,20,MINT)
    line(c,[(x-9,y),(x-3,y+7),(x+10,y-8)],INK,4)

def frame_start(seconds):
    return math.ceil(seconds * FPS - 1e-8) / FPS


def make_timeline():
    clips = [load_voice(VOICES / f"{i:02d}.wav")
             for i in range(1,len(DIALOGUE)+1)]
    natural = sum(map(len, clips)) / SR
    gap_budget = .14 + sum(REACTION_GAPS.get(i, NORMAL_GAP) + 1 / FPS
                            for i in range(len(clips) - 1))
    pace = min(1.15,max(.91,natural/(44.0-gap_budget)))
    timeline = []
    at = 0.0
    for index, ((speaker, chunks), raw) in enumerate(zip(DIALOGUE, clips)):
        clip = fit_audio(raw, pace)
        end = at + len(clip) / SR
        timeline.append(dict(spk=speaker, start=at, end=end, chunks=chunks, audio=clip))
        at = frame_start(end + REACTION_GAPS.get(index, NORMAL_GAP))
    return timeline, at


@lru_cache(maxsize=4)
def room(mood):
    def paint(c):
        artwork = raster(ART / "new-year-room.jpg")
        factor = {"wide": 1.025, "close": 1.12, "offer": 1.065, "end": 1.025}[mood]
        scale = max(W / artwork.get_width(), H / artwork.get_height()) * factor
        w, h = artwork.get_width() * scale, artwork.get_height() * scale
        image(c, artwork, (W-w)/2, (H-h)/2, w, h)
        tint,opacity = {"wide": ("#24163A",.19), "close":("#29183D",.35),
                        "offer":("#152334",.43),"end":("#1A132B",.66)}[mood]
        c.set_source_rgba(*hexc(tint),opacity)
        c.paint()
        backlight(c,272,913,583,hexc("#9877EC"),.24)
        backlight(c,860,1044,697,hexc("#7863DB"),.18)
    return cached_layer(paint)


def paper_rustle():
    t=np.arange(round(.32*SR))/SR
    rng=np.random.default_rng(23)
    rustle=np.diff(rng.normal(0,.20,len(t)),prepend=0)
    return rustle*np.sin(math.pi*t/.32)**2*np.exp(-t*6)

def report_card(c,x,y,s,count,angle=0,cover=False,hide=False):
    """A fictional paper prop, with a tile for each game in Golu's wishlist."""
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(s,s)
    box(c,-405,-246,810,492,"#FFF2B9","#F3D69C",26)
    flat(c,-390,-232,780,464,20,"#FFF3D3")
    for j in range(9):
        y0=-107+j*38
        line(c,[(-360,y0),(360,y0)],"#C2A081",2,.18)
    flat(c,-381,-222,762,93,16,"#262444")
    title(c,"GAMING REPORT CARD" if cover else "2026 GAMING REPORT CARD",
          -174,63,WHITE,x=0,width=728)
    for j in (-1,1):
        disk(c,356*j,-173,8,GOLD)
    line(c,[(4,-106),(4,201)],"#BC936F",3,.62)
    for col,(label,number,color) in enumerate((("WISHLISTED",str(count),CYAN),("PLAYED","1",RED))):
        center=-190 if col==0 else 194
        title(c,"?" if hide else number,-21,189,color,x=center,width=316,
              font="Baloo2.ttf")
        title(c,label,81,45,"#412C47",x=center,width=318,display=False)
    if hide:
        for j in range(6):
            disk(c,-320+j*54,150,8,"#9B857D",.57)
        title(c,"GOLU",153,45,"#493651",x=191,width=288,display=False)
    else:
        for j in range(count):
            col,row=j%12,j//12
            flat(c,-335+25*col,121+21*row,17,16,3,("#40537E","#8A5A84","#318B8D","#BA7355")[j%4])
        box(c,154,116,76,89,"#B97069","#5A436D",11)
        genre_icon(c,"racing",192,158,.28,0)
    c.restore()


def waiting_stack(c,t):
    for j in range(10):
        x=365+j*8
        y=888-j*28
        c.save()
        c.translate(x,y)
        c.rotate(-.09+.03*math.sin(t+j))
        box(c,-107,-52,217,103,LILAC,("#453562","#366379","#62495B")[j%3],14)
        c.restore()
    genre_icon(c,"action",443,637,.55,t)
    disk(c,709,763,132,"#342D53")
    c.arc(709,763,119,0,math.tau)
    c.set_line_width(9)
    c.set_source_rgb(*hexc(GOLD))
    c.stroke()
    for j in range(12):
        a=j*math.tau/12
        line(c,[(709+97*math.cos(a),763+97*math.sin(a)),
                (709+107*math.cos(a),763+107*math.sin(a))],WHITE,5)
    for length,a in ((63,.66),(85,t*3.4)):
        line(c,[(709,763),(709+math.sin(a)*length,763-math.cos(a)*length)],CYAN,8)
    disk(c,709,763,12,GOLD)


def resolution_note(c,t):
    c.save()
    c.translate(518,797)
    c.rotate(-.045)
    box(c,-392,-181,784,361,GOLD,"#FFE7B7",25)
    for j in range(3):
        line(c,[(-349,-45+82*j),(346,-45+82*j)],"#CFA37D",3,.62)
    title(c,"2027:",-106,95,"#4A3962",x=0,width=622,display=False)
    title(c,"WISHLIST KAM,",-6,70,"#483856",x=0,width=645,display=False)
    progress=ease_out(t/.85)
    c.save()
    c.rectangle(-353,32,709*progress,120)
    c.clip()
    title(c,"GAMING ZYADA.",86,76,"#794567",x=0,width=675,display=False)
    c.restore()
    c.translate(-313+624*progress,133)
    c.rotate(-.53)
    flat(c,-5,-15,122,23,8,"#417FA4")
    polygon(c,[(-22,-3),(-4,-15),(-4,8)],"#7C4A62")
    c.restore()


def score(seconds):
    track=np.zeros(round(seconds*SR),np.float32)
    rng=np.random.default_rng(23)
    lead=(69,72,76,None,74,72,67,None,64,71,74,71,69,None,64,67)
    bass=(43,48,45,41)
    beat=.27
    for i in range(math.ceil(seconds/beat)):
        start=round(i*beat*SR)
        n=min(round(.43*SR),len(track)-start)
        if n<=0:
            continue
        t=np.arange(n)/SR
        pitch=lead[i%len(lead)]
        if pitch is not None:
            phase=t*math.tau*440*2**((pitch-69)/12)
            track[start:start+n]+=.31*(np.sin(phase)+.23*np.sin(phase*2.3))*np.exp(-t*13)
        if i%2==0:
            phase=t*math.tau*440*2**((bass[(i//4)%4]-69)/12)
            track[start:start+n]+=.38*np.sin(phase)*np.exp(-t*8)
        noise=np.diff(rng.normal(0,.15,n),prepend=0)*np.exp(-t*76)
        track[start:start+n]+=.22*noise
    return track


class ReportReel:
    def __init__(self):
        self.timeline,self.endcard=make_timeline()
        self.starts=[q["start"] for q in self.timeline]
        self.mixer=Mixer(self.timeline,max(45.04,self.endcard+END_HOLD),("nikki","golu","raju"))
        self.product=raster(ART/"listing-title.png")
        self.price=raster(ART/"listing-price.png")
        self.art=raster(ART/"listing-art.png")
        self.terms=raster(ART/"listing-terms.png")
        self.faq=raster(ART/"store-faq.png")
        self.proofs=raster(ART/"delivery-proofs.png")
        self.price_at=self.starts[5]+.66*(self.timeline[5]["end"]-self.starts[5])
        self.proof_at=self.starts[8]+.64*(self.timeline[8]["end"]-self.starts[8])
        self.change_at=self.starts[10]+.57*(self.timeline[10]["end"]-self.starts[10])

    def line_index(self,t):
        return max(0,bisect_right(self.starts,t)-1)

    def lip_motion(self,name,t):
        line=self.timeline[self.line_index(t)]
        # Mixer smoothing looks one frame on either side. Keep the envelope
        # inside the actual speaking interval so it cannot leak across a cut.
        if line["spk"] != name or not line["start"] <= t < line["end"]:
            return 0.0
        fade=min(1.0,(t-line["start"])*FPS,(line["end"]-t)*FPS)
        return self.mixer.mouth(name,t)*fade

    def actor(self,c,name,x,y,s,t,face,arms,look=(0,0),lean=0):
        line=self.timeline[self.line_index(t)]
        # Hold the final gesture for the short reaction gap instead of
        # continuing it after the person has finished the line.
        pose=max(0.0,min(t,line["end"])-line["start"])
        c.save()
        c.translate(x,y+4*math.sin(pose*4.5+x*.015))
        c.rotate(lean)
        draw_character(c,name,0,0,s,mouth=self.lip_motion(name,t),expr=face,
                       arm=arms,look=look,t=pose,blink=(pose+x*.002)%3.66<.083,sync_mouth=True)
        c.restore()

    def mix(self,path):
        for i,offset,fn,gain in (
            (0,.01,paper_rustle,.58),(0,.08,sfx.boom,.27),(1,.09,sfx.ticks,.26),
            (1,1.88,sfx.pop,.30),(2,.04,sfx.shock,.25),(3,.57,sfx.boing,.20),
            (4,.05,sfx.whoosh,.26),(6,.10,sfx.sparkle,.30),(7,.16,sfx.pop,.21),
            (8,.16,sfx.ding,.24),(8,1.4,sfx.pop,.24),(8,3.2,sfx.ding,.20),
            (9,.18,sfx.whoosh,.24),(11,.07,sfx.pop,.25),(12,.08,sfx.sparkle,.21),
        ):
            self.mixer.add(fn(),self.starts[i]+offset,gain)
        self.mixer.add(sfx.chaching(),self.price_at,.40)
        self.mixer.add(sfx.ding(),self.proof_at,.24)
        self.mixer.add(sfx.pop(),self.change_at,.50)
        self.mixer.add(sfx.sparkle(),self.endcard+.13,.32)
        self.mixer.render(path,music=score(self.mixer.end+1),music_gain=.23)

    def frame(self,t):
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        c=cairo.Context(surface)
        if t>=self.endcard:
            self.finish(c,t)
            return surface
        i=self.line_index(t)
        u=t-self.starts[i]
        mood="close" if i in (1,2,3,7) else "offer" if 5<=i<=9 else "wide"
        paint_layer(c,room(mood))
        c.save()
        zoom=1+(.046 if i in (0,1,3,6,10) else .018)*ease_out(u/.54)
        kick=9*math.sin(75*u)*max(0,1-u/.21) if i in (1,10) else 0
        c.translate(514+kick,945)
        c.scale(zoom,zoom)
        c.translate(-514,-945)
        if i<=2 or i>=10:
            self.report(c,i,t,u)
        elif i<=4:
            self.waiting(c,i,t,u)
        elif i<=6:
            self.offer(c,i,t,u)
        elif i<=8:
            self.trust(c,i,t)
        else:
            self.plan(c,t,u)
        c.restore()
        if i in (3,5,7,9,10) and u<.12:
            x=1450*ease_out(u/.12)
            polygon(c,[(x-149,0),(x,0),(x-270,H),(x-415,H)],CYAN if i in (5,9) else LILAC)
        paint_layer(c,stage_grade())
        logo(c,x=916,y=240,size=126)
        c.save()
        c.translate(485,0)
        c.scale(.865,1)
        c.translate(-540,0)
        caption(c,self.timeline,t,cy=1455,size=60)
        c.restore()
        return surface

    def report(self,c,i,t,u):
        callback=i>=10
        changed=callback and t>=self.change_at
        if i==0:
            title(c,"GOLU KA 2026",389,116,GOLD)
        elif callback:
            title(c,"47 → 48" if changed else "EK AUR GAME?!",390,120,RED if changed else GOLD,
                  font="Baloo2.ttf" if changed else None)
        else:
            title(c,"SIRF EK?!" if i==1 else "SALE KA WAIT…",397,117,RED if i==1 else GOLD)
        angle=-.056 if i in (0,10) else -.02
        scale=1.0 if i==0 or callback else 1.065
        if changed:
            scale+=.03*math.exp(-max(0,t-self.change_at)*5)
        report_card(c,515,757,scale,48 if changed else 47,angle,hide=i==0)
        if callback:
            self.actor(c,"raju",832,1210,.70,t,"smirk",("hip","hold"),(-.95,-.1),.09)
            self.actor(c,"nikki",558,1195,.84,t,"doubt",("hip","hold"),(-.92,-.18),.033)
            self.actor(c,"golu",235,1185,.90,t,"confused" if i!=11 else "smirk",
                       ("head","hip"),(.83,-.19),-.11)
            if i==10:
                phone(c,345,1250,94,141,LILAC)
                disk(c,392,1318,13,RED)
            return
        self.actor(c,"golu",245,1167,1.00,t,"confused" if i<2 else "smirk",
                   ("head","hip"),(.88,-.36),-.09)
        self.actor(c,"nikki",763,1134,1.02,t,"doubt" if i!=1 else "shock",
                   ("cheer","hip"),(-.93,-.33),.10)

    def waiting(self,c,i,t,u):
        if i==3:
            title(c,"WISHLIST",370,95,WHITE,x=389,width=560)
            line(c,[(675,338),(725,388)],RED,13)
            line(c,[(725,338),(675,388)],RED,13)
            title(c,"WAITING LIST",490,111,GOLD,x=470,width=722)
            tick(c,863,489)
        else:
            title(c,"RESOLUTION BADAL!",420,102,MINT)
        waiting_stack(c,t)
        self.actor(c,"golu",226,1192,.95,t,"confused",("head","hip"),(.87,-.23),-.095)
        if i==3:
            self.actor(c,"nikki",793,1144,.97,t,"smirk",("thumbs","hip"),(-.91,-.23),.085)
        else:
            self.actor(c,"nikki",529,1248,.69,t,"smirk",("hip","hold"),(.87,-.19),.03)
            self.actor(c,"raju",822+180*(1-ease_out(u/.41)),1118,.92,t,"smirk",
                       ("hip","hold"),(-.97,-.05),.08)

    def listing(self,c,y,large=True):
        x,w,h=111,805,369 if large else 265
        phone(c,x,y,w,h,LILAC)
        if large:
            card_fit(c,self.art,x+35,y+29,215,h-58)
            card_fit(c,self.product,x+261,y+46,517,75)
            card_fit(c,self.price,x+261,y+142,153,57)
            title(c,"WINDOWS  ·  ACCOUNT-BASED OFFLINE",y+253,37,CYAN,x=x+511,
                  width=485,display=False)
            title(c,URL.upper(),y+310,33,WHITE,x=x+515,width=462,display=False)
        else:
            card_fit(c,self.product,x+43,y+35,662,83)
            card_fit(c,self.price,x+55,y+124,150,53)
            title(c,"ACCOUNT-BASED OFFLINE ACTIVATION",y+210,42,CYAN,x=x+w*.5,
                  width=732,display=False)

    def offer(self,c,i,t,u):
        if t>=self.price_at-.1:
            title(c,"PC GAMES",361,104,WHITE)
            title(c,f"{PRICE} SE*",491,150,GOLD,
                  zoom=.76+.24*ease_out_back((t-self.price_at+.1)/.36))
        else:
            title(c,"YE DEKH, GOLU!",408,104,CYAN)
        self.listing(c,580)
        self.actor(c,"raju",239,1165,.91,t,"smirk",("hip","hold"),(.86,-.28),-.08)
        self.actor(c,"nikki",514,1212,.74,t,"doubt",("hip","hold"),(-.85,-.32),-.025)
        self.actor(c,"golu",799,1147,.94,t,"excited" if i==6 else "happy",
                   ("hip","head"),(-.93,-.23),.081)
        if i==6:
            for j in range(4):
                star(c,650+j*66,993+18*math.sin(u*4+j),7+j%3*3,n=4)
                c.set_source_rgba(*hexc(GOLD),.74)
                c.fill()

    def trust(self,c,i,t):
        title(c,"PROOF DIKHAO!" if i==7 else (
            "STORE FAQ" if t<self.proof_at else "DELIVERY PROOFS ON WEBSITE"),
            404,99,PINK if i==7 else MINT)
        if i==7:
            phone(c,195,584,649,320,LILAC)
            title(c,"PAYMENT SE PEHLE",703,68,WHITE)
            title(c,"PROOF DIKHAO!",803,63,CYAN)
        elif t<self.proof_at:
            evidence_screen(c,self.faq,118,540,797,252,LILAC)
            for j,label in enumerate(("GST REGISTERED","UDYAM (MSME) REGISTERED","2,000+ CUSTOMERS")):
                y=834+j*82
                box(c,166,y-34,695,69,MINT,"#243749",17)
                if t>=self.starts[8]+.13+j*1.15:
                    tick(c,217,y)
                title(c,label,y,41,WHITE,x=537,width=578,display=False)
        else:
            evidence_screen(c,self.proofs,114,544,807,461,MINT)
            c.save()
            rrect(c,150,848,738,115,13)
            c.clip()
            c.translate(125,835)
            c.scale(1.88,1.4)
            c.set_source_surface(self.proofs,-52,-401)
            c.paint()
            c.restore()
        self.actor(c,"golu",145,1231,.64,t,"confused" if i==7 else "happy",
                   ("hip","down"),(.91,-.14),-.07)
        self.actor(c,"nikki",456,1212,.85,t,"doubt" if i==7 else "smirk",
                   ("hold","hip"),(.9,-.17),-.036)
        self.actor(c,"raju",790,1199,.86,t,"smirk",("hold","hip"),(-.93,-.15),.085)

    def plan(self,c,t,u):
        if u<2.05:
            title(c,"GAME • PLAN • ACTIVATION",394,86,GOLD)
            self.listing(c,508,False)
            evidence_screen(c,self.terms,124,811,783,278,LILAC)
        else:
            title(c,"NAYA RESOLUTION",401,110,CYAN)
            resolution_note(c,u-2.05)
        self.actor(c,"nikki",226,1261,.70,t,"smirk",("hip","hold"),(.87,-.25),-.10)
        self.actor(c,"golu",502,1258,.77,t,"happy",("hip","hold"),(.91,-.25),-.032)
        self.actor(c,"raju",801,1245,.77,t,"smirk",("hip","hold"),(-.87,-.29),.10)

    def finish(self,c,t):
        paint_layer(c,room("end"))
        paint_layer(c,stage_grade())
        for j in range(24):
            x=(j*173+22*math.sin(t+j))%W
            y=240+(j*116-27*t)%1315
            star(c,x,y,3+j%4,n=4)
            c.set_source_rgba(*hexc(GOLD if j%3 else CYAN),.40)
            c.fill()
        title(c,"CHEAP PC GAMES STORE",405,89,WHITE)
        title(c,"NEW YEAR,",563,125,CYAN)
        title(c,"NEW GAMES!",693,128,GOLD)
        title(c,f"PC GAMES {PRICE} SE*",888,96,WHITE)
        box(c,94,1016,848,123,GOLD,"#FFDA7A",26)
        title(c,URL,1078,76,"#302443",x=518,width=793,display=False)
        title(c,"LINK IN BIO",1215,73,CYAN)
        title(c,"*Selected games/plans. Check listing details.",1352,40,WHITE,width=820,display=False)
        logo(c,x=916,y=240,size=126)


def cover(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    c=cairo.Context(surface)
    paint_layer(c,room("wide"))
    backlight(c,367,921,591,hexc("#8461DC"),.32)
    backlight(c,751,1176,501,hexc("#EC7E75"),.24)
    title(c,"GAMING MEIN",367,125,WHITE,x=489,width=851)
    title(c,"FAIL?!",491,156,GOLD,tilt=-.042)
    report_card(c,517,844,1.00,47,-.055,cover=True)
    draw_character(c,"golu",263,1284,1.19,mouth=.8,expr="shock",arm=("head","hip"),
                   look=(.82,-.24),t=.45)
    draw_character(c,"nikki",753,1260,1.06,mouth=0,expr="doubt",arm=("cheer","hip"),
                   look=(-.92,-.14),t=.60)
    paint_layer(c,stage_grade())
    logo(c,x=924,y=306,size=110)
    surface.write_to_png(str(path))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--cover",action="store_true")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"out")
    args=parser.parse_args()
    font_dir=Path(os.environ.get("CPGS_FONT_DIR",draw.FONTS))
    draw.FONTS=str(font_dir)+os.sep
    required=[font_dir/"LuckiestGuy.ttf",font_dir/"Baloo2.ttf",LOGO,ART/"new-year-room.jpg"]
    if not args.cover:
        names=("listing-title.png","listing-price.png","listing-art.png","listing-terms.png",
               "store-faq.png","delivery-proofs.png")
        required.extend([*(ART/name for name in names),*(VOICES/f"{i:02d}.wav" for i in range(1,14))])
    missing=[str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing inputs:\n  "+"\n  ".join(missing))
    out=args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.cover:
        cover(out/f"{NAME}_cover.png")
        return
    movie=ReportReel()
    print(f"duration {movie.mixer.NF/FPS:.3f}, end card {movie.endcard:.3f}",flush=True)
    print([(i+1,round(line["start"],2),round(line["end"],2))
           for i,line in enumerate(movie.timeline)],flush=True)
    if args.preview:
        times=[line["start"]+.64*(line["end"]-line["start"]) for line in movie.timeline]
        times.extend([0,movie.price_at+.24,movie.starts[8]+2.8,movie.proof_at+.23,movie.endcard+.73,movie.starts[9]+3.35])
        for i,t in enumerate(times,1):
            movie.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        cover(out/f"{NAME}_cover.png")
        save_srt(movie,out/f"{NAME}.srt")
        return
    with TemporaryDirectory(prefix="render-reel023-",dir=out) as temp:
        sound=Path(temp)/"mix.wav"
        video=Path(temp)/f"{NAME}.mp4"
        movie.mix(str(sound))
        encode_video(movie,sound,video)
        subprocess.run(["ffmpeg","-hide_banner","-v","error","-xerror","-i",str(video),
                        "-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
        video.replace(out/video.name)
    cover(out/f"{NAME}_cover.png")
    save_srt(movie,out/f"{NAME}.srt")


if __name__=="__main__":
    main()
