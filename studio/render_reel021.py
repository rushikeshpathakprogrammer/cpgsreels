"""CPGS Reel 021 — ₹40,000 Ka Wallpaper."""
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
    hexc, paint_text, rrect, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, load_voice
import sfx

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/reel021"
LOGO = ART / "cpgs-logo.png"
VOICES = ROOT / "audio/reel021"
NAME = "reel021_40000_ka_wallpaper"
URL = "cheappcgames.in.net"
PRICE = "₹100"
GOLD, WHITE, PINK, MINT, CYAN = "#FFDA77", "#FFF6E9", "#FF9ABF", "#A4F9D4", "#81DEFD"
RED, LILAC, INK = "#FF705F", "#C1ABFA", "#150F2C"
DIALOGUE = [
    ("nikki", ("*CHALEES HAZAAR* KA PC…", "AUR GAME *EK BHI NAHI?!*")),
    ("golu", ("SAARE PAISE *PC MEIN* LAG GAYE YAAR!",)),
    ("nikki", ("TOH BHAI… *WALLPAPER* DEKHNE KE LIYE", "GAMING PC BANAYA HAI?")),
    ("golu", ("NAYA GAME LENE KE LIYE TOH", "*GPU BECHNA* PADEGA!")),
    ("raju", ("OYE! *GPU NAHI BECHNA HAI,*", "BUDGET MEIN GAME *DHOONDHNA HAI!*")),
    ("raju", ("*CHEAP PC GAMES STORE* PE DEKH!", "PC GAMES SHURU HI HOTE HAIN", "SIRF *₹100* SE!")),
    ("golu", ("*₹100?!* BHAI, MERA GPU BACH GAYA!",)),
    ("nikki", ("RUKO! *ITNA SASTA?*", "PAYMENT SE PEHLE *PROOF KYA HAI?*")),
    ("raju", ("STORE *GST REGISTERED* HAI,", "*UDYAM* YAANI *MSME REGISTERED* BHI.", "AUR GENUINE CUSTOMER DELIVERY KE", "*WHATSAPP PROOFS* WEBSITE PE DEKH SAKTI HAI!")),
    ("raju", ("APNE *PC* KE HISAAB SE GAME CHOOSE KAR,", "AUR ORDER SE PEHLE *PLAN* AUR", "*ACTIVATION DETAILS* CHECK KAR LENA!")),
    ("nikki", ("FINALLY! *WALLPAPER* KO RETIREMENT MIL GAYI!",)),
    ("golu", ("AB MERA PC SACH MEIN *GAMING PC* HAI!",)),
    ("raju", ("TERA BHI GAME *BUDGET TIGHT* HAI?", "*LINK BIO MEIN* HAI!")),
]
SCENES = ((0,1,3.28),(1,3,10.0),(3,5,16.3),(5,7,24.10),
          (7,9,36.0),(9,10,42.0),(10,13,48.5))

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


@lru_cache(maxsize=5)
def room(mood):
    def paint(c):
        surf=raster(ART/"gaming-room.jpg")
        factor=1.10 if mood=="close" else 1.025
        scale=max(W/surf.get_width(),H/surf.get_height())*factor
        w,h=surf.get_width()*scale,surf.get_height()*scale
        image(c,surf,(W-w)/2,(H-h)/2,w,h)
        tone={"wide":("#23183E",.21),"close":("#2C1E42",.35),
              "deal":("#15324C",.32),"end":("#110F2B",.56)}[mood]
        c.set_source_rgba(*hexc(tone[0]),tone[1])
        c.paint()
        backlight(c,294,881,660,hexc("#B14B85"),.19)
        backlight(c,844,940,604,hexc("#4B8DE5"),.24)
    return cached_layer(paint)


def fan(c,x,y,r,t,phase):
    colors=(CYAN,LILAC,PINK,CYAN)
    c.save()
    c.translate(x,y)
    ellipse(c,0,0,r,r)
    fill_stroke(c,hexc("#161A32"),3,hexc("#2F3A5B"))
    c.arc(0,0,r+2,0,math.tau)
    c.set_line_width(2)
    c.set_source_rgba(*hexc(LILAC),.56)
    c.stroke()
    for j in range(4):
        start=phase+t*.87+j*math.tau/4
        c.arc(0,0,r-3,start,start+1.49)
        c.set_line_width(max(3,r*.14))
        c.set_source_rgba(*hexc(colors[j]),.84+.13*math.sin(t*3+j))
        c.stroke()
    for j in range(6):
        c.save()
        c.rotate(j*math.tau/6+t*5.1+phase)
        c.move_to(2,1)
        c.curve_to(1,-r*.40,r*.45,-r*.69,r*.58,-r*.36)
        c.curve_to(r*.59,-r*.13,r*.19,r*.03,2,1)
        c.close_path()
        c.set_source_rgb(*hexc("#54597A"))
        c.fill()
        c.restore()
    disk(c,0,0,r*.15,LILAC)
    c.restore()


def tower(c,x,y,s,t):
    """Glass side, GPU and chassis rails stay consistent in every shot."""
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    backlight(c,134,184,243,hexc("#796AE2"),.27)
    polygon(c,[(3,33),(50,0),(192,0),(230,28),(191,55)],"#3A4162",INK,5)
    polygon(c,[(3,33),(190,48),(190,364),(3,340)],"#282840",INK,6)
    polygon(c,[(190,48),(230,28),(230,342),(190,364)],"#171D36",INK,5)
    polygon(c,[(13,49),(176,61),(176,328),(13,313)],"#151C35","#656681",3)
    line(c,[(27,83),(27,256),(143,274)],"#34475A",3)
    for k in range(6):
        line(c,[(39+k*9,96),(39+k*9,144)],"#374459",2.5)
    fan(c,57,118,28,t,.1)
    fan(c,125,131,28,t,.65)
    flat(c,30,175,128,49,7,"#363951")
    line(c,[(30,177),(149,186)],CYAN,4,.73)
    fan(c,64,199,13,t,1.4)
    fan(c,108,203,13,t,2.1)
    title(c,"GPU",205,17,WHITE,x=140,width=36,display=False)
    c.move_to(145,213)
    c.curve_to(170,230,145,253,164,276)
    c.set_source_rgb(*hexc("#9279A0"))
    c.set_line_width(3)
    c.stroke()
    c.save()
    c.move_to(13,49)
    c.line_to(176,61)
    c.line_to(176,328)
    c.line_to(13,313)
    c.close_path()
    c.clip()
    glass=cairo.LinearGradient(3,54,189,301)
    glass.add_color_stop_rgba(0,*hexc(CYAN),.12)
    glass.add_color_stop_rgba(.38,*hexc("#8EAEE9"),.05)
    glass.add_color_stop_rgba(1,*hexc(LILAC),.20)
    c.set_source(glass)
    c.paint()
    line(c,[(16,230),(108,61)],WHITE,3,.20)
    line(c,[(33,271),(147,64)],LILAC,7,.20)
    c.restore()
    # Front column and I/O.
    for k in range(3):
        fan(c,208,107+76*k,14,t,1.2*k)
    line(c,[(188,56),(188,332)],CYAN,3,.54)
    line(c,[(19,320),(176,335)],PINK,4,.89)
    line(c,[(22,326),(173,340)],PINK,2,.38)
    disk(c,211,63,3,MINT,.89)
    flat(c,18,339,26,20,3,"#18162F")
    flat(c,158,352,24,22,3,"#18162F")
    line(c,[(204,360),(223,371),(247,371)],"#484B6B",5)
    c.restore()


def wallpaper(c,x,y,w,h):
    c.save()
    c.translate(x,y)
    c.scale(w/480,h/260)
    gradient(c,0,0,480,260,((0,"#5A80BB"),(.57,"#D8B7D4"),(1,"#F5CC9B")))
    disk(c,367,81,28,"#F8D5A5",.88)
    polygon(c,[(0,167),(80,72),(112,119),(167,44),(254,156),(318,98),(480,174),(480,260),(0,260)],"#505E87")
    polygon(c,[(91,132),(167,44),(216,111),(173,91),(156,108),(135,85)],"#C7CCDE")
    polygon(c,[(191,119),(215,108),(254,156),(297,133),(318,98),(366,140),(335,134),(321,124),(310,142),(275,153)],"#A5AECF")
    polygon(c,[(0,186),(70,158),(152,177),(235,159),(306,174),(411,144),(480,160),(480,260),(0,260)],"#517378")
    polygon(c,[(0,216),(78,185),(179,202),(251,176),(362,198),(480,172),(480,260),(0,260)],"#638A72")
    polygon(c,[(0,235),(106,210),(179,219),(293,198),(393,217),(480,197),(480,260),(0,260)],"#385F62")
    polygon(c,[(154,260),(245,232),(309,228),(300,215),(266,210),(275,222),(231,223),(116,260)],"#A1B0B1")
    for j,(tx,ty) in enumerate(((34,222),(71,214),(93,223),(389,222),(426,214),(449,207))):
        h0=12+(j%3)*5
        polygon(c,[(tx-h0/3,ty),(tx,ty-h0),(tx+h0/3,ty)],"#294A51")
    c.restore()


def original_game(c,x,y,w,h,t):
    c.save()
    c.translate(x,y)
    c.scale(w/480,h/260)
    gradient(c,0,0,480,260,((0,"#1B2249"),(.62,"#594384"),(1,"#191D49")))
    for j in range(19):
        disk(c,(j*47+11*t)%480,(j*23)%106,1+j%2,WHITE,.56)
    polygon(c,[(0,149),(75,122),(155,149),(243,127),(316,136),(409,108),(480,135),(480,260),(0,260)],"#313664")
    polygon(c,[(200,154),(279,154),(443,260),(29,260)],"#273C61",CYAN,2.5)
    for k in range(7):
        z=((k*.15+t*.55)%1)**2
        y0=154+106*z
        line(c,[(201-171*z,y0),(279+163*z,y0)],"#9C67F4",2,.61)
    for j in range(3):
        p=((t*.47+j*.36)%1)**2
        xx=241+(j-1)*(33+81*p)
        yy=155+92*p
        disk(c,xx,yy,3+4*p,GOLD)
    ship=238+55*math.sin(t*3.0)
    polygon(c,[(ship,213),(ship-21,241),(ship,235),(ship+22,241)],CYAN,INK,3)
    line(c,[(ship,239),(ship,251)],PINK,5,.78)
    c.restore()


def monitor(c,x,y,w,h,t,mode="idle"):
    c.save()
    c.translate(x,y)
    flat(c,w*.45,h-4,w*.10,54,6,"#33364D")
    flat(c,w*.33,h+44,w*.34,14,5,"#525476")
    rrect(c,0,0,w,h,17)
    fill_stroke(c,hexc("#262742"),5,hexc("#74779A"))
    p=12
    c.save()
    rrect(c,p,p,w-2*p,h-2*p-8,9)
    c.clip()
    if mode=="play":
        original_game(c,p,p,w-2*p,h-2*p-8,t)
    else:
        wallpaper(c,p,p,w-2*p,h-2*p-8)
        if mode=="empty":
            box(c,w*.11,h*.63,w*.77,h*.20,LILAC,"#272643",12)
            title(c,"GAME LIBRARY: EMPTY",h*.73,max(25,int(w*.069)),WHITE,
                  x=w*.5,width=w*.70,display=False)
        else:
            for k in range(3):
                flat(c,p+10,p+11+k*30,16,15,3,WHITE)
                line(c,[(p+9,p+30+k*30),(p+30,p+30+k*30)],WHITE,2,.85)
    c.restore()
    disk(c,w-22,h-8,2.8,MINT)
    c.restore()


def desktop(c,y,x=90,width=852):
    polygon(c,[(x+43,y),(x+width-62,y),(x+width,y+31),(x,y+31)],"#4A3B57",INK,5)
    flat(c,x+2,y+29,width-4,23,7,"#322943")
    line(c,[(x+33,y+37),(x+width-33,y+37)],LILAC,2,.36)


def peripherals(c,x,y,s):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    polygon(c,[(-140,45),(186,45),(244,121),(-193,121)],"#342946","#2C223E",3)
    polygon(c,[(-107,48),(66,48),(90,94),(-125,94)],"#20263E","#67759D",3)
    for row in range(3):
        for col in range(9):
            flat(c,-99+col*18-row*3,55+row*11,13,7,2,("#AB83E5","#78D5EF","#E89DBF")[(row+col)%3])
    ellipse(c,156,76,22,26)
    fill_stroke(c,hexc("#35415D"),4,hexc("#7D7CAB"))
    line(c,[(155,53),(156,72)],CYAN,3)
    c.restore()


def open_wallet(c,x,y,s):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    c.rotate(-.10)
    polygon(c,[(-119,-25),(-93,-83),(0,-62),(98,-83),(123,-25),(110,71),(0,58),(-109,72)],"#754B59",INK,6)
    polygon(c,[(-100,-28),(-78,-60),(0,-44),(79,-63),(103,-30),(92,30),(0,14),(-91,31)],"#271F37","#A9716C",5)
    line(c,[(0,-45),(0,54)],"#B88574",4,.81)
    line(c,[(-94,46),(0,36),(95,45)],"#DC9D82",2,.77)
    c.restore()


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


def make_timeline():
    timeline=[]
    at=.03
    for first,stop,boundary in SCENES:
        gap=.13
        clips=[load_voice(VOICES/f"{i+1:02d}.wav") for i in range(first,stop)]
        remaining=max(1,boundary-at-gap*(stop-first))
        pace=min(1.18,max(1,sum(map(len,clips))/SR/remaining))
        for i,raw in enumerate(clips,first):
            name,chunks=DIALOGUE[i]
            clip=fit_audio(raw,pace)
            end=at+len(clip)/SR
            timeline.append(dict(spk=name,start=at,end=end,chunks=chunks,audio=clip))
            at=end+gap
        at=max(at,boundary)
    return timeline,at


def score(duration,deal,finale):
    music=np.zeros(round(duration*SR),np.float32)
    rng=np.random.default_rng(21)
    suspense=(45,52,57,52,43,50,55,50,41,48,55,48,44,51,56,51)
    glow=(48,55,62,55,43,50,55,62,45,52,60,55,41,48,55,60)
    beat=.303
    for i in range(math.ceil(duration/beat)):
        at=i*beat
        start=round(at*SR)
        count=min(len(music)-start,round(.42*SR))
        t=np.arange(count)/SR
        notes=suspense if at<deal else glow
        phase=t*math.tau*440*2**((notes[i%len(notes)]-69)/12)
        pick=(1-np.exp(-t*170))*np.exp(-t*(8.5 if at>finale else 10.7))
        noise=np.diff(rng.normal(0,.16,count),prepend=0)*np.exp(-t*89)
        music[start:start+count]+=(np.sin(phase)*.42+np.sin(phase*2)*.15)*pick+.22*noise
    return music


class WallpaperReel:
    def __init__(self):
        self.timeline,self.endcard=make_timeline()
        self.starts=[q["start"] for q in self.timeline]
        self.mixer=Mixer(self.timeline,self.endcard+2.9,("nikki","golu","raju"))
        self.art=raster(ART/"listing-art.png")
        self.product=raster(ART/"listing-title.png")
        self.price=raster(ART/"listing-price.png")
        self.terms=raster(ART/"listing-terms.png")
        self.faq=raster(ART/"store-faq.png")
        self.proofs=raster(ART/"delivery-proofs.png")
        self.price_at=self.starts[5]+.72*(self.timeline[5]["end"]-self.starts[5])
        self.proof_at=self.starts[8]+.55*(self.timeline[8]["end"]-self.starts[8])

    def actor(self,c,name,x,y,s,t,face,arms,look=(0,0),lean=0):
        c.save()
        c.translate(x,y+4*math.sin(t*4.8+x*.016))
        c.rotate(lean)
        draw_character(c,name,0,0,s,mouth=self.mixer.mouth(name,t),expr=face,arm=arms,
                       look=look,t=t,blink=(t+x*.002)%3.65<.082)
        c.restore()

    def mix(self,path):
        for i,delay,fn,level in (
            (0,.02,sfx.boom,.40),(1,.09,sfx.shock,.23),(2,.62,sfx.pop,.31),
            (3,.14,sfx.boom,.31),(4,.07,sfx.whoosh,.26),(6,.18,sfx.sparkle,.28),
            (7,.12,sfx.pop,.21),(8,.23,sfx.ding,.23),(8,1.78,sfx.pop,.24),
            (9,.14,sfx.whoosh,.24),(10,.30,sfx.ding,.28),(11,.25,sfx.sparkle,.32),
        ):
            self.mixer.add(fn(),self.starts[i]+delay,level)
        self.mixer.add(sfx.chaching(),self.price_at,.40)
        self.mixer.add(sfx.pop(),self.proof_at,.26)
        self.mixer.add(sfx.sparkle(),self.endcard+.11,.31)
        self.mixer.render(path,music=score(self.mixer.end+1,self.starts[5],self.starts[10]),music_gain=.24)

    def frame(self,t):
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        c=cairo.Context(surface)
        if t>=self.endcard:
            self.finish(c,t)
            return surface
        i=max(0,bisect_right(self.starts,t)-1)
        u=max(0,t-self.starts[i])
        mood="close" if i in (1,2,3,7) else "deal" if 5<=i<10 else "wide"
        paint_layer(c,room(mood))
        c.save()
        zoom=1+(.039 if i in (0,2,3,6,10) else .015)*ease_out(u/.63)
        kick=8*math.sin(60*u)*max(0,1-u/.24) if i in (0,3) else 0
        c.translate(521+kick,947)
        c.scale(zoom,zoom)
        c.translate(-521,-947)
        self.shot(c,i,t,u)
        c.restore()
        if i in (4,5,7,9,10) and u<.13:
            x=1510*ease_out(u/.13)
            color=CYAN if i in (5,9,10) else LILAC
            polygon(c,[(x-112,0),(x,0),(x-275,H),(x-401,H)],color)
        paint_layer(c,stage_grade())
        logo(c,x=919,y=232,size=125)
        c.save()
        c.translate(485,0)
        c.scale(.89,1)
        c.translate(-540,0)
        caption(c,self.timeline,t,cy=1461,size=61)
        c.restore()
        return surface

    def shot(self,c,i,t,u):
        if i==0 or i>=10:
            self.desk_shot(c,i,t,u)
        elif i<3:
            self.wallet_shot(c,i,t,u)
        elif i<5:
            self.gpu_shot(c,i,t,u)
        elif i<7:
            self.deal_shot(c,i,t,u)
        elif i<9:
            self.trust_shot(c,i,t)
        else:
            self.plan_shot(c,t)

    def desk_shot(self,c,i,t,u):
        play=i>=10
        if play:
            title(c,"WALLPAPER RETIRED" if i==10 else "AB HUI NA GAMING!",404,101,
                  GOLD if i==10 else MINT)
        else:
            title(c,"₹40,000 KA PC",365,116,WHITE)
            title(c,"0 GAMES?!",493,153,GOLD,tilt=-.025)
        desktop(c,931)
        monitor(c,107,595,495,295,t,"play" if play else "idle")
        tower(c,645,548,1.07,t)
        peripherals(c,383,857,.68)
        if play:
            c.save()
            c.translate(660,991)
            c.rotate(.055)
            box(c,-79,-54,158,100,GOLD,"#372D4D",14)
            wallpaper(c,-68,-44,136,66)
            title(c,"RETIRED",32,22,GOLD,x=0,width=122,display=False)
            c.restore()
        self.actor(c,"golu",267,1136,1.00,t,"excited" if play else "smirk",
                   ("hip","hold") if play else ("head","hip"),(.84,-.47),-.083)
        if play:
            self.actor(c,"raju",846,1187,.69,t,"smirk",("hip","down"),(-.84,-.22),.073)
            peripherals(c,327,1299,.62)
        self.actor(c,"nikki",574 if play else 790,1126,.87 if play else 1.01,t,
                   "laugh" if play else "doubt",("hip","hold") if play else ("thumbs","hip"),
                   (-.85,-.30),.088)

    def wallet_shot(self,c,i,t,u):
        title(c,"₹40,000 KA",366,123,WHITE)
        title(c,"WALLPAPER",497,140,GOLD,tilt=-.03)
        desktop(c,954,338,665)
        monitor(c,406,629,461,276,t,"empty")
        tower(c,834,638,.57,t)
        self.actor(c,"golu",277,1080,1.23,t,"sad" if i==1 else "confused",
                   ("hip","hold"),(.91,-.16),-.10)
        self.actor(c,"nikki",766,1151,.88,t,"smirk",("hip","hold"),(-.88,-.16),.10)
        open_wallet(c,498,1277,.79)

    def gpu_shot(self,c,i,t,u):
        title(c,"GPU BECHNA PADEGA?!" if i==3 else "GPU KO REHNE DE!",
              408,105,RED if i==3 else CYAN)
        monitor(c,87,638,400,240,t)
        self.actor(c,"golu",293,1131,1.13,t,"shock" if i==3 else "confused",
                   ("head","hold"),(.86,-.07),-.06)
        tower(c,441,837,.91,t)
        if i==3:
            phone(c,783,684,153,247,LILAC)
            title(c,"GAME",750,31,WHITE,x=861,width=120,display=False)
            title(c,"₹₹₹",832,41,RED,x=858,width=120,display=False)
            self.actor(c,"nikki",803,1137,.80,t,"smirk",("hip","hold"),(-.92,-.13),.08)
        else:
            arrive=297*(1-ease_out(u/.40))
            self.actor(c,"raju",815+arrive,1081,.99,t,"smirk",("hip","hold"),(-.94,-.07),.105)

    def listing(self,c,y,large):
        w,h=(815,366) if large else (807,270)
        x=109
        phone(c,x,y,w,h,LILAC)
        if large:
            card_fit(c,self.art,x+34,y+27,203,h-53)
            card_fit(c,self.product,x+261,y+44,523,76)
            card_fit(c,self.price,x+268,y+144,147,57)
            title(c,"WINDOWS  ·  ACCOUNT-BASED OFFLINE",y+248,38,CYAN,x=x+510,
                  width=487,display=False)
            title(c,"CHEAPPCGAMES.IN.NET",y+308,32,WHITE,x=x+497,width=463,display=False)
        else:
            card_fit(c,self.product,x+48,y+35,653,89)
            card_fit(c,self.price,x+60,y+129,154,55)
            title(c,"ACCOUNT-BASED OFFLINE ACTIVATION",y+212,37,CYAN,x=x+w*.50,
                  width=720,display=False)

    def deal_shot(self,c,i,t,u):
        reveal=t-self.price_at
        if reveal>=-.13:
            title(c,"PC GAMES",357,102,WHITE)
            title(c,f"{PRICE} SE*",491,148,GOLD,zoom=.74+.26*ease_out_back((reveal+.13)/.35))
        else:
            title(c,"BHAI, YE DEKH!",416,112,CYAN)
        self.listing(c,580,True)
        self.actor(c,"raju",276,1134,.97,t,"smirk",("hip","hold"),(.86,-.38),-.10)
        self.actor(c,"golu",706,1143,1.01,t,"excited",("head","hip"),(-.87,-.17),.08)
        if i==6:
            for j in range(5):
                x=639+52*j
                y=994-18*math.sin(u*5+j)
                star(c,x,y,7+2*j,n=4)
                c.set_source_rgba(*hexc(GOLD),.61)
                c.fill()
        tower(c,840,1000,.62,t)

    def trust_shot(self,c,i,t):
        heading="PROOF KYA HAI?" if i==7 else (
            "PAYMENT SE PEHLE DEKHO" if t<self.proof_at else "CUSTOMER DELIVERY PROOFS")
        title(c,heading,400,95,PINK if i==7 else MINT)
        if i==7:
            phone(c,185,585,665,364,LILAC)
            title(c,"PAYMENT SE PEHLE",719,62,WHITE)
            title(c,"PROOF DEKHO",814,68,CYAN)
        elif t<self.proof_at:
            evidence_screen(c,self.faq,126,568,785,135,LILAC)
            for j,label in enumerate(("GST REGISTERED","UDYAM (MSME) REGISTERED")):
                y=809+j*111
                box(c,183,y-43,669,85,MINT,"#203047",19)
                if t-self.starts[8]>.18+j*1.30:
                    tick(c,227,y)
                title(c,label,y,46,WHITE,x=540,width=558,display=False)
        else:
            evidence_screen(c,self.proofs,115,537,805,456,MINT)
            # Enlarge the nonprivate transaction message already masked in the source.
            c.save()
            rrect(c,146,840,745,122,12)
            c.clip()
            c.translate(123,827)
            c.scale(1.89,1.38)
            c.set_source_surface(self.proofs,-52,-401)
            c.paint()
            c.restore()
        self.actor(c,"golu",166,1215,.64,t,"happy" if i==8 else "confused",
                   ("hip","down"),(.75,-.11),-.09)
        self.actor(c,"nikki",468,1187,.89,t,"doubt" if i==7 else "smirk",
                   ("hold","hip"),(.87,-.19),-.035)
        self.actor(c,"raju",803,1188,.87,t,"smirk",("hold","hip"),(-.85,-.23),.095)

    def plan_shot(self,c,t):
        title(c,"CHECK BEFORE YOU ORDER",354,86,WHITE)
        title(c,"GAME  •  PLAN  •  ACTIVATION",463,56,GOLD,display=False)
        self.listing(c,548,False)
        evidence_screen(c,self.terms,122,852,785,273,LILAC)
        self.actor(c,"nikki",242,1259,.68,t,"smirk",("hip","hold"),(.91,-.27),-.09)
        self.actor(c,"golu",498,1283,.73,t,"normal",("hip","hold"),(.60,-.34),-.035)
        self.actor(c,"raju",785,1267,.77,t,"smirk",("hip","hold"),(-.84,-.33),.096)

    def finish(self,c,t):
        paint_layer(c,room("end"))
        paint_layer(c,stage_grade())
        for j in range(16):
            x=(j*147+12*math.sin(t+j))%W
            y=250+(j*129-t*26)%1270
            disk(c,x,y,2+j%3,GOLD if j%2 else CYAN,.28)
        title(c,"CHEAP PC GAMES",444,105,WHITE)
        title(c,"STORE",555,120,WHITE)
        title(c,f"PC GAMES {PRICE} SE*",747,102,GOLD)
        box(c,102,878,837,121,CYAN,"#ACEEFA",26)
        title(c,URL,940,78,"#242645",x=520,width=785,display=False)
        title(c,"LINK IN BIO",1090,77,CYAN)
        title(c,"*Selected games/plans. Check listing details.",1231,41,WHITE,width=830,display=False)
        logo(c,x=919,y=232,size=125)


def cover(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    c=cairo.Context(surface)
    paint_layer(c,room("wide"))
    backlight(c,762,874,477,hexc("#7788F5"),.31)
    backlight(c,271,1188,447,hexc(GOLD),.22)
    title(c,"₹40,000 KA PC",399,132,WHITE,width=908)
    title(c,"0",545,151,RED,x=208,width=142,tilt=-.035,font="Baloo2.ttf")
    title(c,"GAMES?!",551,153,GOLD,x=589,width=613,tilt=-.034)
    desktop(c,1015)
    monitor(c,94,687,510,291,.4)
    tower(c,634,626,1.09,.45)
    peripherals(c,398,977,.68)
    draw_character(c,"nikki",756,1182,.97,mouth=0,expr="doubt",arm=("up","hip"),
                   look=(-.94,-.35),t=.35)
    draw_character(c,"golu",285,1169,1.20,mouth=.58,expr="shock",arm=("head","hold"),
                   look=(.86,-.35),t=.43)
    open_wallet(c,487,1402,.86)
    paint_layer(c,stage_grade())
    logo(c,x=919,y=273,size=128)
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
    required=[font_dir/"LuckiestGuy.ttf",font_dir/"Baloo2.ttf",LOGO,ART/"gaming-room.jpg"]
    if not args.cover:
        assets=("listing-title.png","listing-price.png","listing-art.png","listing-terms.png",
                "store-faq.png","delivery-proofs.png")
        required.extend([*(ART/name for name in assets),*(VOICES/f"{i:02d}.wav" for i in range(1,14))])
    missing=[str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing inputs:\n  "+"\n  ".join(missing))
    out=args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.cover:
        cover(out/f"{NAME}_cover.png")
        return
    movie=WallpaperReel()
    print(f"duration {movie.mixer.NF/FPS:.3f}, end card {movie.endcard:.3f}",flush=True)
    print([(i+1,round(x["start"],2),round(x["end"],2)) for i,x in enumerate(movie.timeline)],flush=True)
    if args.preview:
        times=[x["start"]+.63*(x["end"]-x["start"]) for x in movie.timeline]
        times.extend([0,movie.price_at+.25,movie.starts[8]+1.9,movie.proof_at+.21,movie.endcard+.85])
        for i,t in enumerate(times,1):
            movie.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        cover(out/f"{NAME}_cover.png")
        save_srt(movie,out/f"{NAME}.srt")
        return
    with TemporaryDirectory(prefix="render-reel021-",dir=out) as temp:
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
