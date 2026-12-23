"""CPGS Reel 022 — Santa Ka Budget Over."""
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
ART = ROOT / "assets/reel022"
LOGO = ART / "cpgs-logo.png"
VOICES = ROOT / "audio/reel022_winter_sale"
GIFT_VOICE = ROOT / "audio/reel022_winter_gift/10.wav"
NAME = "reel022_santa_ka_budget_over_winter_sale"
URL, PRICE = "cheappcgames.in.net", "₹100"
GOLD, WHITE, RED, PINK = "#FFD674", "#FFF4E4", "#FF776E", "#FF9DB9"
MINT, CYAN, LILAC, INK = "#A3F5C3", "#88DFFA", "#C8AAF2", "#160E27"

DIALOGUE = [
    ("golu", ("NIKKI! SANTA NE MERI", "WISHLIST *REJECT* KAR DI!")),
    ("nikki", ("AISA KYA *MAANG LIYA?*",)),
    ("golu", ("BAS *BAARAH GAMES* MAANGE THE!",)),
    ("nikki", ("*BAARAH?!* CHRISTMAS GIFT MAANGA THA", "YA POORI *GAME LIBRARY?!*")),
    ("golu", ("AB SANTA KE BHAROSE", "*BAITHA RAHUN KYA?*",)),
    ("raju", ("ARRE, SANTA KA *WAIT KYUN?*", "APNE *BUDGET* MEIN GAMES DHOONDH NA!")),
    ("raju", ("*CHEAP PC GAMES STORE* PE", "PC GAMES SIRF *₹100* SE", "SHURU HOTE HAIN!")),
    ("golu", ("ITNE MEIN?! *SANTA KO CHHUTTI* DE DO!",)),
    ("raju", ("AUR *WINTER SALE* BHI LIVE HAI!", "DO *ELIGIBLE PC GAMES* LO,", "COUPON *CPGS10* SE TEN PERCENT OFF!")),
    ("raju", ("AUR *₹350 SE UPAR* KE ORDERS PAR", "*CANVA PRO* BHI FREE HAI!", "ACCESS KI DETAILS WEBSITE PE DEKH LENA.")),
    ("nikki", ("RUKO! *ITNA SASTA?*", "PAYMENT SE PEHLE *PROOF KYA HAI?*")),
    ("raju", ("*GST REGISTERED* HAI,", "*UDYAM* YAANI *MSME REGISTERED* BHI!", "AUR CUSTOMERS KE ACTUAL *DELIVERY PROOFS*", "WEBSITE PE CHECK KAR SAKTI HAI.")),
    ("raju", ("APNE *BUDGET* KA GAME CHOOSE KAR,", "AUR ORDER SE PEHLE *PLAN* AUR", "*ACTIVATION DETAILS* CHECK KAR LENA!")),
    ("nikki", ("AB SANTA SE *KYA MAANGEGA?*",)),
    ("golu", ("BADI WALI *SSD!*", "AB GAMES RAKHUNGA KAHAAN?!")),
    ("raju", ("TERI BHI *WISHLIST READY* HAI?", "*LINK BIO MEIN* HAI!")),
]
# In a tight exchange, hold a setup only for its intentional reaction beat.
REACTION_GAPS = {2: .24, 13: .23}
NORMAL_GAP = .085
END_HOLD = 3.4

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


def gradient(c,x,y,w,h,stops,r=0):
    ink=cairo.LinearGradient(x,y,x+w*.24,y+h)
    for position,color in stops:
        ink.add_color_stop_rgb(position,*hexc(color))
    c.set_source(ink)
    if r:
        rrect(c,x,y,w,h,r)
    else:
        c.rectangle(x,y,w,h)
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
    clips = [load_voice(GIFT_VOICE if i==10 else VOICES / f"{i:02d}.wav")
             for i in range(1,len(DIALOGUE)+1)]
    natural = sum(map(len, clips)) / SR
    gap_budget = .14 + sum(REACTION_GAPS.get(i, NORMAL_GAP) + 1 / FPS
                            for i in range(len(clips) - 1))
    pace = min(1.15,max(.94,natural/(53.8-gap_budget)))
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
        artwork = raster(ART / "christmas-room.jpg")
        factor = {"wide": 1.025, "close": 1.12, "offer": 1.065, "end": 1.025}[mood]
        scale = max(W / artwork.get_width(), H / artwork.get_height()) * factor
        w, h = artwork.get_width() * scale, artwork.get_height() * scale
        image(c, artwork, (W-w)/2, (H-h)/2, w, h)
        tint,opacity = {"wide": ("#24163A",.19), "close":("#29183D",.35),
                        "offer":("#152334",.43),"end":("#1A132B",.66)}[mood]
        c.set_source_rgba(*hexc(tint),opacity)
        c.paint()
        backlight(c,272,913,583,hexc("#F2B569"),.24)
        backlight(c,860,1044,697,hexc("#7863DB"),.18)
    return cached_layer(paint)


def flat(c,x,y,w,h,r,color):
    rrect(c,x,y,w,h,r)
    c.set_source_rgb(*hexc(color))
    c.fill()


def envelope(c,x,y,s,angle=0):
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(s,s)
    # The wax seal and folds are props for the fictional return letter.
    rrect(c,-244,-134,488,268,24)
    fill_stroke(c,hexc("#803D54"),8,hexc("#2A1732"))
    grad=cairo.LinearGradient(-180,-113,175,132)
    grad.add_color_stop_rgb(0,*hexc("#DB596E"))
    grad.add_color_stop_rgb(1,*hexc("#962D49"))
    rrect(c,-231,-124,462,246,20)
    c.set_source(grad)
    c.fill()
    polygon(c,[(-228,-100),(0,31),(226,-100),(226,-117),(-225,-117)],"#E96A78")
    line(c,[(-223,-94),(0,35),(222,-94)],"#732E50",7)
    line(c,[(-214,112),(-52,10)],"#E97882",3,.74)
    line(c,[(215,111),(60,11)],"#E97882",3,.74)
    disk(c,181,-80,22,"#8D3453")
    disk(c,181,-82,16,"#C55866")
    c.save()
    c.rotate(-.103)
    box(c,-178,-27,356,91,"#FFADA3","#991F46",15)
    title(c,"BUDGET OVER",17,53,"#FFE3D1",x=0,width=330)
    c.restore()
    c.restore()


def gift(c,x,y,s,t,empty=False):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    rise=math.sin(t*2.2)*5
    if empty:
        polygon(c,[(-119,-21),(-81,-76),(88,-76),(122,-21)],"#432B47",INK)
        polygon(c,[(-119,-21),(-81,-58),(87,-58),(122,-21)],"#1F1B35")
        c.save()
        c.translate(25,-105-rise)
        c.rotate(.18)
        box(c,-119,-25,238,42,LILAC,"#8B4260",9)
        flat(c,-17,-20,32,29,5,GOLD)
        c.restore()
    flat(c,-116,-20,232,115,17,"#704151")
    rrect(c,-116,-20,232,115,17)
    fill_stroke(c,hexc("#A45459"),7,hexc("#34213A"))
    flat(c,-16,-14,31,103,4,GOLD)
    line(c,[(-101,76),(102,76)],RED,3,.54)
    c.restore()


def wishlist(c,x,y,s,progress=1,cover=False,height=532):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    width, top = 399, -58
    visible = 77 + (height-77)*max(0,min(1,progress))
    c.save()
    c.rectangle(-211,top-12,422,visible+13)
    c.clip()
    box(c,-width/2,top,width,height,GOLD,"#F2D99D",19)
    flat(c,-181,top+15,362,65,13,"#E9AE6D")
    if not cover:
        title(c,"CHRISTMAS WISHLIST",top+47,34,"#5C374B",x=0,width=337,display=False)
    else:
        for j in range(3):
            line(c,[(-131,top+35+j*13),(132,top+35+j*13)],"#9A596C",3,.46)
    genres=("racing","action","adventure","story")
    colors=("#526B9B","#975073","#487A70","#A28267")
    for j in range(12):
        col,row=j%3,j//3
        xx,yy=-123+123*col,64+102*row
        box(c,xx-46,yy-29,92,76,"#B9857A",colors[j%4],10)
        genre_icon(c,genres[j%4],xx,yy+5,.28,0)
    line(c,[(-145,top+486),(145,top+486)],"#CA8D70",3,.78)
    c.restore()
    scroll_y=top+visible-3
    rrect(c,-209,scroll_y-13,418,32,13)
    fill_stroke(c,hexc("#EDB979"),4,hexc("#834F5D"))
    c.restore()


def ssd_wish(c,x,y,s,angle=0):
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(s,s)
    box(c,-294,-121,588,241,GOLD,"#FFDF9F",26)
    for dx in (-250,252):
        star(c,dx,-69,15,n=4)
        c.set_source_rgb(*hexc("#C7786F"))
        c.fill()
    title(c,"BIGGER SSD",-30,87,"#6C3451",x=0,width=540)
    flat(c,-102,28,204,57,10,"#33465C")
    flat(c,75,36,26,41,3,GOLD)
    for j in range(3):
        flat(c,-89+j*45,36,29,31,4,"#253047")
    disk(c,-87,75,4,MINT)
    c.restore()


def festive_score(seconds):
    sample_count = round(seconds*SR)
    music = np.zeros(sample_count,np.float32)
    melody = (72,76,79,None,77,74,71,None,69,72,76,None,74,72,67,None)
    bass = (48,48,43,43,45,45,43,43)
    rng=np.random.default_rng(22)
    beat=.297
    for i in range(math.ceil(seconds/beat)):
        at=i*beat
        start=round(at*SR)
        count=min(sample_count-start,round(.70*SR))
        t=np.arange(count)/SR
        lead=melody[i%len(melody)]
        if lead is not None:
            phase=t*math.tau*440*2**((lead-69)/12)
            env=(1-np.exp(-t*223))*np.exp(-t*10)
            music[start:start+count]+=(np.sin(phase)+.21*np.sin(phase*2.77)+.12*np.sin(phase*4.05))*.32*env
        if i%2==0:
            note=bass[(i//2)%len(bass)]
            wave=math.tau*440*2**((note-69)/12)*t
            music[start:start+count]+=.35*np.sin(wave)*np.exp(-t*8)*(1-np.exp(-t*160))
        tick=np.diff(rng.normal(0,.13,count),prepend=0)*np.exp(-t*100)
        music[start:start+count]+=.19*tick
    return music


def bell():
    t=np.arange(round(.36*SR))/SR
    return (.51*np.sin(math.tau*1160*t)+.24*np.sin(math.tau*2730*t))*np.exp(-t*14)


def paper_rustle():
    t=np.arange(round(.32*SR))/SR
    rng=np.random.default_rng(23)
    rustle=np.diff(rng.normal(0,.20,len(t)),prepend=0)
    return rustle*np.sin(math.pi*t/.32)**2*np.exp(-t*6)


class SantaReel:
    def __init__(self):
        self.timeline,self.endcard=make_timeline()
        self.starts = [line["start"] for line in self.timeline]
        self.mixer=Mixer(self.timeline,max(56.04,self.endcard+END_HOLD),("golu","nikki","raju"))
        self.product=raster(ART/"listing-title.png")
        self.price=raster(ART/"listing-price.png")
        self.art=raster(ART/"listing-art.png")
        self.terms=raster(ART/"listing-terms.png")
        self.faq=raster(ART/"store-faq.png")
        self.proofs=raster(ART/"delivery-proofs.png")
        self.price_at=self.starts[6]+.60*(self.timeline[6]["end"]-self.starts[6])
        self.proof_at=self.starts[11]+.54*(self.timeline[11]["end"]-self.starts[11])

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
        for i,offset,sound,gain in (
            (0,.00,bell,.26),(0,.13,sfx.boom,.26),(1,.07,sfx.pop,.21),
            (2,.18,paper_rustle,.49),(3,.02,sfx.boing,.25),
            (5,.10,sfx.whoosh,.20),(7,.22,sfx.pop,.29),
            (8,.11,sfx.sparkle,.33),(9,.10,bell,.29),
            (10,.06,bell,.18),(11,.30,sfx.ding,.24),(11,1.8,sfx.pop,.21),
            (12,.06,sfx.whoosh,.21),(14,.07,sfx.boing,.27),(15,.05,bell,.19),
        ):
            self.mixer.add(sound(),self.starts[i]+offset,gain)
        self.mixer.add(sfx.chaching(),self.price_at,.40)
        self.mixer.add(bell(),self.proof_at,.28)
        self.mixer.add(sfx.sparkle(),self.endcard+.12,.30)
        self.mixer.render(path,music=festive_score(self.mixer.end+1),music_gain=.20)

    def frame(self,t):
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        c=cairo.Context(surface)
        if t>=self.endcard:
            self.finish(c,t)
            return surface
        i=self.line_index(t)
        u=t-self.starts[i]
        mood="close" if i in (2,3,10) else "offer" if 6<=i<=12 else "wide"
        paint_layer(c,room(mood))
        c.save()
        zoom=1+(.047 if i in (0,3,7,14) else .018)*ease_out(u/.50)
        c.translate(513,958)
        c.scale(zoom,zoom)
        c.translate(-513,-958)
        if i<2 or i>=13:
            self.letter_shot(c,i,t)
        elif i<4:
            self.wishlist_shot(c,i,t,u)
        elif i<6:
            self.plan_b(c,i,t,u)
        elif i<8:
            self.offer(c,i,t,u)
        elif i<10:
            self.sale(c,i,t,u)
        elif i<12:
            self.trust(c,i,t)
        else:
            self.plan_shot(c,t)
        c.restore()
        if i in (2,6,8,10,13) and u<.12:
            x=1490*ease_out(u/.12)
            polygon(c,[(x-132,0),(x,0),(x-292,H),(x-423,H)],"#C26878" if i in (2,13) else "#D8A25F")
        paint_layer(c,stage_grade())
        logo(c,x=916,y=240,size=126)
        c.save()
        c.translate(486,0)
        c.scale(.89,1)
        c.translate(-540,0)
        caption(c,self.timeline,t,cy=1460,size=58)
        c.restore()
        return surface

    def letter_shot(self,c,i,t):
        ending=i>=13
        if ending:
            title(c,"SANTA SE EK AUR WISH?" if i==13 else "AB SSD CHAHIYE!",
                  402,101,PINK if i==13 else GOLD)
            wishlist(c,143,652,.49,1,cover=True)
        else:
            title(c,"SANTA NE",358,127,WHITE)
            title(c,"REJECT KAR DIYA?!",489,126,GOLD,tilt=-.025)
        if i>=14:
            ssd_wish(c,521,827,.87,-.034)
        else:
            envelope(c,515,854,.99 if not ending else .70,-.09 if i==0 else .065)
        self.actor(c,"golu",282 if not ending else 267,1131,1.07 if not ending else .97,t,
                   "shock" if not ending else "excited" if i>=14 else "confused",
                   ("head","cheer") if not ending else ("head","hip"),(.90,-.28),-.09)
        if ending:
            self.actor(c,"raju",833,1185,.73,t,"smirk",("hip","hold"),(-.88,-.12),.10)
        self.actor(c,"nikki",769 if not ending else 562,1124,.99 if not ending else .85,t,
                   "laugh" if i>=14 else "doubt",("hip","hold"),(-.90,-.22),.08)

    def wishlist_shot(self,c,i,t,u):
        title(c,"BAS 12 GAMES?!",402,130,GOLD,tilt=-.02)
        progress=1 if i==3 else ease_out((u+.14)/.91)
        wishlist(c,520,588,.96,progress)
        self.actor(c,"golu",213,1185,.92,t,"smirk" if i==2 else "confused",
                   ("head","hip"),(.93,-.33),-.092)
        self.actor(c,"nikki",804,1146,.99,t,"doubt",("hip","hold"),(-.92,-.29),.085)
        if i==3:
            for k in range(3):
                star(c,791+k*38,930+8*math.sin(u*3+k),8+k*3,n=4)
                c.set_source_rgba(*hexc(GOLD),.62)
                c.fill()

    def plan_b(self,c,i,t,u):
        title(c,"SANTA KE BHAROSE?" if i==4 else "SANTA KA WAIT KYUN?",
              414,108,GOLD if i==4 else MINT)
        self.actor(c,"golu",299,1110,1.18 if i==4 else .97,t,"sad" if i==4 else "confused",
                   ("hip","hold"),(.87,-.07),-.11)
        if i==4:
            gift(c,674,1008,1.33,t,empty=True)
            self.actor(c,"nikki",798,1194,.79,t,"smirk",("hip","hold"),(-.92,-.1),.09)
        else:
            enter=183*(1-ease_out(u/.36))
            self.actor(c,"raju",774+enter,1089,1.07,t,"smirk",("hip","hold"),(-.91,-.15),.078)
            gift(c,503,1281,.58,t,empty=True)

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
            title(c,"PC GAMES",362,107,WHITE)
            title(c,f"{PRICE} SE*",494,149,GOLD,
                  zoom=.76+.24*ease_out_back((t-self.price_at+.10)/.40))
        else:
            title(c,"DEKH YE OPTION!",424,105,GOLD)
        self.listing(c,584)
        self.actor(c,"raju",269,1158,.98,t,"smirk",("hip","hold"),(.83,-.35),-.08)
        self.actor(c,"golu",729,1164,1.00,t,"excited" if i==7 else "happy",
                   ("head","hip"),(-.84,-.32),.08)
        if i==7:
            for j in range(6):
                star(c,601+j*52,1001+13*math.sin(u*4+j),7+j%3*4,n=4)
                c.set_source_rgba(*hexc(GOLD),.67)
                c.fill()

    def sale(self,c,i,t,u):
        title(c,"WINTER SALE IS LIVE",390,104,WHITE)
        if i==8:
            title(c,"BUY 2 ELIGIBLE PC GAMES",544,68,GOLD)
            title(c,"GET 10% OFF",730,125,MINT)
            for j,genre in enumerate(("racing","action")):
                x=171+j*128
                c.save()
                c.translate(x,940)
                c.rotate((2*j-1)*.07)
                box(c,-58,-76,116,152,LILAC,"#554168",13)
                genre_icon(c,genre,0,-3,.43,t)
                c.restore()
            box(c,407,884,490,109,GOLD,"#FFD778",27)
            title(c,"CODE  CPGS10",941,62,"#482642",x=652,width=455,display=False)
        else:
            title(c,"ORDERS OVER ₹350",540,86,GOLD)
            title(c,"FREE CANVA PRO ACCESS*",672,88,MINT)
            gift(c,521,904,.96+ease_out_back(u/.48)*.12,t)
            title(c,"*Check gift access terms before ordering.",784,44,WHITE,display=False)
        self.actor(c,"raju",283,1169,.94,t,"smirk",("hip","hold"),(.91,-.29),-.076)
        self.actor(c,"golu",727,1181,.87,t,"excited",("head","hip"),(-.90,-.31),.105)

    def trust(self,c,i,t):
        heading="PROOF KYA HAI?" if i==10 else (
            "PAYMENT SE PEHLE DEKHO" if t<self.proof_at else "WHATSAPP DELIVERY PROOFS")
        title(c,heading,406,96,PINK if i==10 else MINT)
        if i==10:
            phone(c,174,586,680,345,LILAC)
            title(c,"PAYMENT SE PEHLE",710,72,WHITE)
            title(c,"PROOF DEKHO",809,67,CYAN)
        elif t<self.proof_at:
            evidence_screen(c,self.faq,124,563,787,135,LILAC)
            for j,label in enumerate(("GST REGISTERED","UDYAM (MSME) REGISTERED")):
                y=796+j*115
                box(c,167,y-42,705,86,MINT,"#253447",17)
                if t>=self.starts[11]+.20+j*1.38:
                    tick(c,213,y)
                title(c,label,y,48,WHITE,x=539,width=604,display=False)
        else:
            evidence_screen(c,self.proofs,117,549,803,464,MINT)
            c.save()
            rrect(c,148,852,741,121,12)
            c.clip()
            c.translate(123,839)
            c.scale(1.89,1.38)
            c.set_source_surface(self.proofs,-52,-401)
            c.paint()
            c.restore()
        self.actor(c,"golu",147,1240,.61,t,"happy",("hip","down"),(.81,-.13),-.085)
        self.actor(c,"nikki",458,1200,.89,t,"doubt" if i==10 else "smirk",
                   ("hold","hip"),(.84,-.16),-.025)
        self.actor(c,"raju",803,1189,.86,t,"smirk",("hold","hip"),(-.92,-.20),.072)

    def plan_shot(self,c,t):
        title(c,"CHECK BEFORE YOU ORDER",356,89,WHITE)
        title(c,"BUDGET  •  GAME PLAN  •  ACTIVATION",474,51,GOLD,display=False)
        self.listing(c,553,False)
        evidence_screen(c,self.terms,124,857,783,278,LILAC)
        self.actor(c,"golu",226,1287,.69,t,"normal",("hip","hold"),(.84,-.26),-.104)
        self.actor(c,"nikki",493,1267,.70,t,"happy",("hip","hold"),(.88,-.27),-.025)
        self.actor(c,"raju",783,1267,.76,t,"smirk",("hip","hold"),(-.91,-.31),.093)

    def finish(self,c,t):
        paint_layer(c,room("end"))
        paint_layer(c,stage_grade())
        for j in range(15):
            x=(j*177+11*math.sin(t+j))%W
            y=236+(j*121-20*t)%1391
            disk(c,x,y,2+j%3,GOLD if j%2 else MINT,.31)
        title(c,"CHEAP PC GAMES STORE",398,85,WHITE)
        title(c,"WINTER SALE IS LIVE",515,76,MINT)
        title(c,f"PC GAMES {PRICE} SE*",629,79,GOLD)
        box(c,105,715,832,175,GOLD,"#3D2949",25)
        title(c,"2 ELIGIBLE PC GAMES  ·  10% OFF",770,55,WHITE,display=False)
        title(c,"CODE  CPGS10",835,66,GOLD,display=False)
        box(c,105,932,832,163,MINT,"#293745",25)
        title(c,"ORDERS OVER ₹350",980,49,WHITE,display=False)
        title(c,"FREE CANVA PRO ACCESS*",1045,57,MINT,display=False)
        box(c,105,1144,832,109,GOLD,"#FFD775",27)
        title(c,URL,1200,73,"#382345",x=520,width=780,display=False)
        title(c,"LINK IN BIO",1302,54,CYAN)
        title(c,"*Selected games/plans. Check gift access terms.",
              1398,36,WHITE,width=823,display=False)
        logo(c,x=916,y=240,size=126)


def cover(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    c=cairo.Context(surface)
    paint_layer(c,room("wide"))
    backlight(c,295,1097,510,hexc(GOLD),.33)
    backlight(c,805,1001,535,hexc("#BE5782"),.24)
    title(c,"SANTA NE BHI",398,133,WHITE,width=937)
    title(c,"REJECT",542,119,RED,x=213,width=363,tilt=-.022)
    title(c,"KAR DIYA?!",546,119,GOLD,x=685,width=530,tilt=-.022)
    box(c,279,641,487,64,GOLD,"#8E4053",19)
    title(c,"WINTER SALE LIVE",674,45,WHITE,width=452,display=False)
    wishlist(c,890,844,.77,1,cover=True,height=755)
    draw_character(c,"golu",276,1098,1.24,mouth=.22,expr="shock",arm=("head","hold"),
                   look=(.89,-.22),t=.31)
    draw_character(c,"nikki",693,1110,1.04,mouth=0,expr="doubt",arm=("hip","hold"),
                   look=(-.92,-.21),t=.41)
    envelope(c,370,1342,.67,-.125)
    paint_layer(c,stage_grade())
    logo(c,x=916,y=273,size=133)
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
    required=[font_dir/"LuckiestGuy.ttf",font_dir/"Baloo2.ttf",LOGO,ART/"christmas-room.jpg"]
    if not args.cover:
        names=("listing-title.png","listing-price.png","listing-art.png","listing-terms.png",
               "store-faq.png","delivery-proofs.png")
        required.extend([*(ART/name for name in names),GIFT_VOICE,*(VOICES/f"{i:02d}.wav" for i in range(1,17) if i!=10)])
    missing=[str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing inputs:\n  "+"\n  ".join(missing))
    out=args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.cover:
        cover(out/f"{NAME}_cover.png")
        return
    movie=SantaReel()
    print(f"duration {movie.mixer.NF/FPS:.3f}, end card {movie.endcard:.3f}",flush=True)
    print([(i+1,round(line["start"],2),round(line["end"],2))
           for i,line in enumerate(movie.timeline)],flush=True)
    if args.preview:
        times=[line["start"]+.64*(line["end"]-line["start"]) for line in movie.timeline]
        times.extend([0,movie.price_at+.24,movie.starts[11]+1.85,movie.proof_at+.23,movie.endcard+.73])
        for i,t in enumerate(times,1):
            movie.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        cover(out/f"{NAME}_cover.png")
        save_srt(movie,out/f"{NAME}.srt")
        return
    with TemporaryDirectory(prefix="render-reel022-",dir=out) as temp:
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
