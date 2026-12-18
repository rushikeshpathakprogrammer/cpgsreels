"""CPGS Reel 020 — Golu Ki Search History."""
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
    H, W, draw_character, ease_out, ease_out_back, ellipse, fill_stroke, gamepad,
    hexc, paint_text, rrect, star, text_surface,
)
from reelkit import FPS, SR, Mixer, backlight, caption, load_voice
import sfx

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/reel020"
LOGO = ROOT / "assets/logo.png"
VOICES = ROOT / "audio/reel020"
URL = "cheappcgames.in.net"
PRICE = "₹100"
GOLD, WHITE, PINK, MINT, CYAN = "#FFD76A", "#FFF7EC", "#FF9CC4", "#A4F9D4", "#80E3FF"
RED, LILAC, INK = "#FF788D", "#C9B4FF", "#100E25"
DIALOGUE = [
    ("nikki", ("GOLU! TERI *SEARCH HISTORY*", "MIL GAYI!")),
    ("golu", ("NAHIII! *TEESRI WALI* MAT PADHNA!",)),
    ("nikki", ("PC GAMES *HUNDRED RUPEES KE ANDAR*…", "DISCOUNT KAB AAYEGA…", "GOLU, TU GAME DHOONDH RAHA HAI", "YA *SCHOLARSHIP?*")),
    ("nikki", ("TEESRI SEARCH…", "*GAME KHARIDUN* YA *MOMOS KHAUN?*")),
    ("golu", ("DONO CHAHIYE YAAR!", "*BUDGET HI NAHI HAI!*")),
    ("raju", ("BHAI, *CHEAP PC GAMES STORE* DEKH!", "WAHAN GAMES SIRF *₹100* SE", "SHURU HOTE HAIN!")),
    ("golu", ("MATLAB *MOMOS* BHI CANCEL NAHI KARNE?!",)),
    ("nikki", ("EK MINUTE! *ITNA SASTA?*", "PAYMENT SE PEHLE *TRUST* KAISE KARUN?")),
    ("raju", ("*GST REGISTERED* HAI,", "*UDYAM* YAANI *MSME REGISTERED* BHI.", "CUSTOMERS KE ACTUAL *DELIVERY PROOFS*", "WEBSITE PAR DEKH SAKTI HAI!")),
    ("raju", ("PEHLE GAME KA *PLAN* AUR", "*ACTIVATION DETAILS* CHECK KAR.", "PHIR JO *BUDGET* MEIN FIT HO,", "WAHI CHOOSE KAR!")),
    ("nikki", ("ARRE! AB SEARCH KAR RAHA HAI…", "*RAJU KO THANK YOU* KAISE BOLUN?")),
    ("golu", ("*CHUP KAR YAAR!*",)),
    ("raju", ("*LINK BIO MEIN* HAI, BHAI!",)),
]
SCENES = ((0,2,4.15),(2,3,10.65),(3,5,16.60),(5,7,24.30),
          (7,9,35.75),(9,10,42.60),(10,13,48.30))
FIRST_SEARCH = "PC games under ₹100"
NEXT_SEARCH = "Next gaming sale kab hai?"
THIRD_SEARCH = "Game kharidun ya momos khaun?"
FINAL_SEARCH = "Raju ko thank you kaise bolun?"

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


def title(c, value, y, size, color=WHITE, *, x=520, width=890, display=True, zoom=1, tilt=0):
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

@lru_cache(maxsize=5)
def room(look):
    def paint(c):
        artwork = raster(ART/"rgb-room.jpg")
        multiplier = 1.13 if look=="close" else 1.03
        scale = max(W/artwork.get_width(), H/artwork.get_height())*multiplier
        w, h = artwork.get_width()*scale, artwork.get_height()*scale
        image(c,artwork,(W-w)/2 + (32 if look=="close" else 0),(H-h)/2,w,h)
        shades = {"wide":("#21123F",.30), "close":("#131935",.46),
                  "pink":("#381F56",.46), "mint":("#152C42",.28),
                  "end":("#17112B",.64)}
        color, opacity = shades[look]
        c.set_source_rgba(*hexc(color),opacity)
        c.paint()
        backlight(c,246,914,650,hexc("#8664EE"),.30)
        backlight(c,862,1020,680,hexc(MINT if look=="mint" else "#674EFF"),.21)
    return cached_layer(paint)


def rounded(c,x,y,w,h,r,color):
    rrect(c,x,y,w,h,r)
    c.set_source_rgb(*hexc(color))
    c.fill()


def search_icon(c,x,y,color):
    c.arc(x,y,13,0,math.tau)
    c.set_source_rgb(*hexc(color))
    c.set_line_width(4)
    c.stroke()
    line(c,[(x+10,y+10),(x+22,y+22)],color,4)


def browser(c, y, mode, first=True, second=True, scale=1):
    c.save()
    c.translate(514,y)
    c.scale(scale,scale)
    box(c,-415,-209,830,340 if mode=="cover" else 420,CYAN,"#242241",30)
    rounded(c,-412,-205,824,75,25,"#302B55")
    for j,color in enumerate((RED,GOLD,MINT)):
        disk(c,-370+25*j,-168,6,color)
    search_icon(c,-191,-171,CYAN)
    title(c,"HISTORY", -169,43,WHITE,x=-61,width=200)
    if mode!="cover":
        title(c,"GOLU’S LAPTOP",-168,27,CYAN,x=264,width=235,display=False)
    if mode in ("third","final"):
        box(c,-370,-83,740,190,GOLD if mode=="third" else PINK,"#312847",23)
        query = THIRD_SEARCH if mode=="third" else FINAL_SEARCH
        search_icon(c,-320,-15,GOLD if mode=="third" else PINK)
        title(c,query,-14,53,WHITE,x=25,width=631,display=False)
        title(c,"THIRD SEARCH" if mode=="third" else "NEW SEARCH",58,31,
              GOLD if mode=="third" else PINK,x=7,width=300,display=False)
    else:
        for i,(value,visible) in enumerate(((FIRST_SEARCH,first),(NEXT_SEARCH,second))):
            if mode=="cover" and i==1:
                continue
            yy=-72+94*i
            rounded(c,-372,yy-35,744,72,17,"#3C385D")
            search_icon(c,-332,yy-6,GOLD if i==0 else CYAN)
            title(c,value if visible else "···",yy,48,WHITE,x=5,width=637,display=False)
        y=29 if mode=="cover" else 78
        polygon(c,[(-371,y),(339,y),(373,y+33),(373,y+79),(-371,y+79)],"#3D254D",RED,3)
        polygon(c,[(339,y),(339,y+33),(373,y+33)],"#815075")
        title(c,"03  ·  SEARCH HIDDEN",y+39,35,"#FFC3C8",x=0,width=640,display=False)
    if mode!="cover":
        title(c,"FICTIONAL SEARCH HISTORY",181,27,LILAC,x=2,width=569,display=False)
    c.restore()


def laptop_base(c,y):
    polygon(c,[(224,y),(796,y),(896,y+63),(134,y+63)],"#4E4778",INK,6)
    polygon(c,[(326,y+12),(702,y+12),(729,y+41),(295,y+41)],"#282949")
    for j in range(10):
        x=322+39*j
        line(c,[(x,y+13),(x-6,y+40)],"#716795",2,.7)
    line(c,[(148,y+61),(887,y+61)],CYAN,3,.53)


def wallet(c,x,y,s,angle):
    c.save()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(s,s)
    box(c,-101,-60,202,121,GOLD,"#704758",17)
    rounded(c,-83,-51,164,24,11,"#352641")
    line(c,[(-78,43),(78,43)],"#D48474",2,.72)
    rounded(c,12,-7,87,42,12,"#945C66")
    disk(c,69,13,7,GOLD)
    c.restore()


def momo(c,x,y,s):
    c.save()
    c.translate(x,y)
    c.scale(s,s)
    c.move_to(-37,17)
    c.curve_to(-48,-2,-23,-27,0,-40)
    c.curve_to(22,-26,44,-6,38,12)
    c.curve_to(25,31,-24,35,-37,17)
    c.close_path()
    fill_stroke(c,hexc("#FFDEA8"),5,hexc("#5D3D52"))
    for start in (-17,0,17):
        line(c,[(start,11),(start*.60,-7),(0,-29)],"#A96D66",2.6,.88)
    c.restore()


def balance(c,t,y):
    angle=.105*math.sin(t*3.1)-.07
    left_y=y+56-210*math.sin(angle)
    right_y=y+56+210*math.sin(angle)
    line(c,[(514,y-50),(514,y+185)],"#AF93DE",14)
    line(c,[(442,y+185),(592,y+185)],LILAC,14)
    line(c,[(304,left_y-74),(724,right_y-74)],GOLD,10)
    disk(c,514,y-17,13,GOLD)
    for x,plate_y,color in ((304,left_y+87,CYAN),(724,right_y+87,PINK)):
        for direction in (-1,1):
            line(c,[(x,plate_y-161),(x+direction*105,plate_y)],color,3,.70)
        ellipse(c,x,plate_y,107,20)
        fill_stroke(c,hexc("#A296D1"),4,hexc(INK))
    c.save()
    c.translate(304,left_y+18)
    c.rotate(-.11)
    box(c,-57,-73,114,129,CYAN,"#5442A5",12)
    gamepad(c,0,-12,.31,0,"#232244")
    c.restore()
    for shift,height,s in ((-57,8,.76),(11,-15,.82),(58,4,.69)):
        momo(c,724+shift,right_y+44+height,s)
    for j in range(3):
        y0=right_y+3-10*math.sin(t*2.7+j)
        x0=683+j*40
        c.move_to(x0,y0)
        c.curve_to(x0+17,y0-14,x0-15,y0-32,x0+3,y0-47)
        c.set_source_rgba(*hexc("#FFF3D2"),.59)
        c.set_line_width(4)
        c.stroke()


def page_card(c,surface,x,y,w,max_height,color):
    image_height = min(max_height, w*surface.get_height()/surface.get_width())
    box(c,x-12,y-12,w+24,image_height+24,color,"#232139",22)
    c.save()
    rrect(c,x,y,w,image_height,10)
    c.clip()
    f = w/surface.get_width()
    image(c,surface,x,y,w,surface.get_height()*f)
    c.restore()
    return image_height


def tick(c,x,y):
    disk(c,x,y,18,MINT)
    line(c,[(x-8,y-1),(x-3,y+5),(x+8,y-7)],INK,4)


def browser_click():
    t=np.arange(round(.065*SR))/SR
    return (.53*np.sin(t*math.tau*(2300-t*13000))*np.exp(-t*67)).astype(np.float32)


def scratch():
    t=np.arange(round(.30*SR))/SR
    rng=np.random.default_rng(20)
    noise=np.diff(rng.normal(0,1,len(t)),prepend=0)
    phase=t*math.tau*(940-2110*t)
    return ((.27*np.sin(phase)+.055*noise)*np.sin(np.pi*t/.30)**2).astype(np.float32)


def room_score(duration):
    score=np.zeros(round(duration*SR),np.float32)
    rng=np.random.default_rng(20)
    notes=(43,50,55,50,46,53,58,53,48,55,60,55,41,48,53,48)
    tempo=.322
    for i in range(math.ceil(duration/tempo)):
        start=round(i*tempo*SR)
        count=min(round(.47*SR),len(score)-start)
        t=np.arange(count)/SR
        phase=t*math.tau*440*2**((notes[i%len(notes)]-69)/12)
        pluck=(1-np.exp(-t*185))*np.exp(-t*10)
        click=np.diff(rng.normal(0,.16,count),prepend=0)*np.exp(-t*63)
        score[start:start+count]+=pluck*(.43*np.sin(phase)+.19*np.sin(2*phase))+.22*click
    return score


def make_timeline():
    timeline=[]
    at=.035
    for first,stop,boundary in SCENES:
        clips=[load_voice(VOICES/f"{i+1:02d}.wav") for i in range(first,stop)]
        gap=.14
        available=max(1,boundary-at-(stop-first)*gap)
        ratio=max(1.0,sum(map(len,clips))/SR/available)
        pace=min(ratio,1.18)
        for i,clip in enumerate(clips,first):
            actor,chunks=DIALOGUE[i]
            clip=fit_audio(clip,pace)
            end=at+len(clip)/SR
            timeline.append(dict(spk=actor,start=at,end=end,chunks=chunks,audio=clip))
            at=end+gap
        at=max(at,boundary)
    return timeline,at


class SearchHistoryReel:
    def __init__(self):
        self.timeline,self.endcard=make_timeline()
        self.starts=[entry["start"] for entry in self.timeline]
        self.mixer=Mixer(self.timeline,self.endcard+3.0,("nikki","raju","golu"))
        self.listing=raster(ART/"listing-price.png")
        self.terms=raster(ART/"listing-terms.png")
        self.faq=raster(ART/"store-faq.png")
        self.proof=raster(ART/"delivery-proofs.png")
        self.price_at=self.starts[5]+.70*(self.timeline[5]["end"]-self.starts[5])
        self.proof_at=self.starts[8]+.51*(self.timeline[8]["end"]-self.starts[8])

    def mix(self,path):
        cues=[
            (0,.00,scratch,.48),(1,.08,sfx.shock,.24),(2,.26,browser_click,.39),
            (2,1.93,browser_click,.42),(3,.89,sfx.whoosh,.38),(3,2.28,sfx.pop,.25),
            (4,.15,sfx.boing,.29),(6,.14,sfx.pop,.25),(7,.09,browser_click,.34),
            (8,.22,sfx.ding,.27),(8,1.40,browser_click,.33),(9,.13,sfx.whoosh,.26),
            (10,.20,browser_click,.42),(11,.13,sfx.pop,.39),(12,.06,sfx.ding,.24),
        ]
        for i,offset,effect,gain in cues:
            self.mixer.add(effect(),self.starts[i]+offset,gain)
        self.mixer.add(sfx.ding(),self.price_at,.43)
        self.mixer.add(browser_click(),self.proof_at,.32)
        self.mixer.add(sfx.sparkle(),self.endcard+.17,.35)
        music=room_score(self.mixer.end+1)
        music[:int(.28*SR)]*=.12
        self.mixer.render(path,music=music,music_gain=.235)

    def actor(self,c,name,x,y,s,t,face,arms,look=(0,0),tilt=0):
        c.save()
        c.translate(x,y+5*math.sin(t*5+x*.02))
        c.rotate(tilt)
        draw_character(c,name,0,0,s,mouth=self.mixer.mouth(name,t),expr=face,
                       arm=arms,look=look,t=t,blink=(t+x*.003)%3.77<.09)
        c.restore()

    def frame(self,t):
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        c=cairo.Context(surface)
        if t>=self.endcard:
            self.finish(c,t)
            return surface
        i=max(0,bisect_right(self.starts,t)-1)
        u=max(0,t-self.starts[i])
        mood="close" if i==2 else "pink" if i in (3,4,7) else "mint" if 5<=i<=9 else "wide"
        paint_layer(c,room(mood))
        c.save()
        zoom=1+(.047 if i in (1,3,6,11) else .016)*ease_out(u/.50)
        xkick=10*math.sin(67*u)*max(0,1-u/.22) if i==1 else 0
        c.translate(540+xkick,972)
        c.scale(zoom,zoom)
        c.translate(-540,-972)
        self.shot(c,i,t,u)
        c.restore()
        if i in (3,5,9,10) and u<.16:
            front=1420*ease_out(u/.16)
            polygon(c,[(front-201,0),(front,0),(front-313,H),(front-518,H)],
                    "#D691DA" if i in (3,10) else "#66BEB8")
        paint_layer(c,stage_grade())
        logo(c,x=924,y=234,size=126)
        caption(c,self.timeline,t,cy=1463,size=58)
        return surface

    def shot(self,c,i,t,u):
        if i<=1 or i>=10:
            self.callback(c,i,t,u)
        elif i==2:
            self.closeup(c,t,u)
        elif i<=4:
            self.reveal(c,i,t,u)
        elif i<=6:
            self.offer(c,i,t,u)
        elif i<=8:
            self.trust(c,i,t,u)
        else:
            self.activation(c,t,u)

    def callback(self,c,i,t,u):
        a=self.actor
        payoff=i>=10
        if payoff:
            title(c,"EK AUR SEARCH?!",395,102,PINK)
        else:
            title(c,"SEARCH HISTORY",358,107,WHITE)
            title(c,"MIL GAYI!",477,125,GOLD,tilt=-.037)
        panel_y=734 if not payoff else 726
        browser(c,panel_y,"final" if payoff and (i!=10 or u>=1.20) else "opening",second=False,scale=.85)
        laptop_base(c,panel_y+181)
        if payoff:
            a(c,"raju",506,1125,.75,t,"smirk",("hip","thumbs"),(.67,.10),.025)
        reach=15*math.sin(u*11)*math.exp(-u*1.4) if i in (1,11) else 0
        a(c,"golu",245+reach,1145,.99,t,"smirk" if payoff else "shock",
          ("head","hold") if i in (1,11) else ("head","hip"),(.92,-.54),-.105)
        a(c,"nikki",804,1080,1.03,t,"laugh" if payoff else "smirk",
          ("up","hip"),(-.94,-.32),.070)

    def closeup(self,c,t,u):
        query_zoom=.98+.02*ease_out(u/.42)
        title(c,"₹100 KE ANDAR?!",401,104,GOLD,zoom=query_zoom)
        browser(c,753,"close",first=u>.10,second=u>1.70,scale=1.02)
        self.actor(c,"golu",278,1213,.89,t,"confused",("head","hip"),(.86,-.49),-.11)
        self.actor(c,"nikki",787,1167,.91,t,"doubt",("hold","hip"),(-.84,-.13),.105)

    def reveal(self,c,i,t,u):
        title(c,"GAME YA MOMOS?" if i==3 else "BUDGET HI NAHI HAI!",
              397,101,PINK if i==3 else GOLD)
        offset=22*(1-ease_out((t-self.starts[3])/.34))
        box(c,111,537+offset,812,107,LILAC,"#292244",25)
        search_icon(c,168,588+offset,GOLD)
        if i==4 or u>=.95:
            title(c,THIRD_SEARCH,589+offset,56,WHITE,x=547,width=667,display=False)
            balance(c,t,747)
        else:
            title(c,"03  ·  SEARCH HIDDEN",589+offset,45,LILAC,x=535,width=690,display=False)
        self.actor(c,"golu",325,1185,1.00,t,"sad" if i==4 else "confused",
                   ("hip","hold"),(.9,-.26),-.10)
        self.actor(c,"nikki",768,1128,.91,t,"laugh",("hip","shrug"),(-.92,-.12),.12)
        wallet(c,503,1286,.82,-.12)

    def offer(self,c,i,t,u):
        reveal=t-self.price_at
        if reveal>=-.13:
            title(c,"PC GAMES",383,105,WHITE)
            title(c,f"{PRICE} SE*",524,150,GOLD,zoom=.76+.24*ease_out_back((reveal+.13)/.35))
        else:
            title(c,"BHAI, YE DEKH!",429,111,CYAN)
        # Keep the original product title and price pixels from the live listing.
        page_card(c,self.listing,111,655,805,350,GOLD)
        title(c,"ACTUAL STORE LISTING",909,34,CYAN,x=516,display=False)
        self.actor(c,"raju",268,1202,.92,t,"smirk",("hip","hold"),(.77,-.32),-.09)
        self.actor(c,"golu",782,1191,.93,t,"excited" if i==6 else "happy",
                   ("hip","head"),(-.81,-.35),.09)
        c.save()
        c.translate(501,1337)
        c.rotate(-.21)
        box(c,-53,-78,106,156,LILAC,"#1D243A",17)
        rrect(c,-45,-69,90,121,10)
        c.clip()
        image(c,self.listing,-45,-54,90,23)
        title(c,PRICE,11,29,GOLD,x=0,width=85,display=False)
        c.restore()

    def trust(self,c,i,t,u):
        title(c,"TRUST KAISE KARUN?" if i==7 else "PAYMENT SE PEHLE DEKHO",
              398,97,PINK if i==7 else MINT)
        if i==7:
            box(c,133,609,765,315,LILAC,"#292448",33)
            title(c,"ITNA SASTA?",683,67,WHITE)
            title(c,"PROOF KAHAN DEKHUN?",822,60,CYAN)
        elif t<self.proof_at:
            page_card(c,self.faq,113,569,811,292,LILAC)
            for j,label in enumerate(("GST REGISTERED","UDYAM / MSME REGISTERED")):
                y=926+78*j
                box(c,171,y-35,690,71,MINT,"#253447",16)
                tick(c,216,y)
                title(c,label,y,43,WHITE,x=528,width=590,display=False)
        else:
            page_card(c,self.proof,117,546,803,465,MINT)
            title(c,"DELIVERY PROOFS ON WEBSITE",1049,47,MINT)
        self.actor(c,"golu",151,1212,.66,t,"confused" if i==7 else "happy",
                   ("hip","down"),(.86,-.11),-.11)
        self.actor(c,"nikki",466,1222,.9,t,"doubt" if i==7 else "smirk",
                   ("hip","hold"),(.84,-.18),-.035)
        self.actor(c,"raju",829,1203,.84,t,"smirk",
                   ("hold","hip"),(-.8,-.2),.08)

    def activation(self,c,t,u):
        title(c,"CHECK BEFORE YOU ORDER",382,86,CYAN)
        title(c,"PLAN  •  ACTIVATION  •  PRICE",495,52,GOLD,display=False)
        height=page_card(c,self.terms,113,590,807,389,CYAN)
        title(c,"GTA IV · WINDOWS · ACCOUNT-BASED OFFLINE",625+height,39,WHITE,display=False)
        self.actor(c,"nikki",154,1217,.69,t,"happy",("hip","thumbs"),(.84,-.18),-.10)
        self.actor(c,"golu",462,1224,.91,t,"normal",("hip","hold"),(.94,-.24),-.03)
        self.actor(c,"raju",818,1180,.93,t,"smirk",("hold","hip"),(-.84,-.41),.08)

    def finish(self,c,t):
        paint_layer(c,room("end"))
        paint_layer(c,stage_grade())
        for j in range(16):
            x=(j*179+14*math.sin(t+j))%W
            y=236+(j*113-31*t)%1425
            disk(c,x,y,2+j%4,CYAN if j%3 else GOLD,.29)
        u=t-self.endcard
        title(c,"CHEAP PC GAMES",436,102,WHITE)
        title(c,"STORE",548,120,WHITE)
        title(c,f"PC GAMES {PRICE} SE*",744,103,GOLD,zoom=.88+.12*ease_out_back(u/.35))
        box(c,90,898,846,124,CYAN,"#A8F1F1",28)
        title(c,URL,961,77,"#202342",x=513,width=810,display=False)
        title(c,"LINK IN BIO",1118,75,CYAN)
        title(c,"*Selected games/plans. Check listing details.",1253,39,WHITE,width=800,display=False)
        logo(c,x=924,y=234,size=126)


def cover(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    c=cairo.Context(surface)
    paint_layer(c,room("wide"))
    backlight(c,240,1114,480,hexc(GOLD),.34)
    backlight(c,815,1067,420,hexc(PINK),.31)
    title(c,"SEARCH HISTORY",413,119,WHITE)
    title(c,"LEAK HO GAYI?!",550,130,GOLD,tilt=-.025)
    draw_character(c,"golu",265,1036,1.23,mouth=.79,expr="shock",
                   arm=("head","hold"),look=(.93,.12),t=.57)
    draw_character(c,"nikki",787,1020,1.15,mouth=0,expr="smirk",
                   arm=("hold","hip"),look=(-.98,.16),t=.49)
    browser(c,1372,"cover",second=False,scale=.75)
    laptop_base(c,1470)
    paint_layer(c,stage_grade())
    logo(c,x=922,y=272,size=134)
    surface.write_to_png(str(path))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--preview",action="store_true")
    mode.add_argument("--cover",action="store_true")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"out")
    args=parser.parse_args()
    fonts=Path(os.environ.get("CPGS_FONT_DIR",draw.FONTS))
    draw.FONTS=str(fonts)+os.sep
    required=[fonts/"LuckiestGuy.ttf",fonts/"Baloo2.ttf",LOGO,ART/"rgb-room.jpg"]
    if not args.cover:
        required.extend([*(ART/f for f in ("listing-price.png","listing-terms.png","store-faq.png","delivery-proofs.png")),
                         *(VOICES/f"{i:02d}.wav" for i in range(1,len(DIALOGUE)+1))])
    missing=[str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing inputs:\n  "+"\n  ".join(missing))
    out=args.output_dir.resolve()
    out.mkdir(parents=True,exist_ok=True)
    name="reel020_golu_ki_search_history"
    if args.cover:
        cover(out/f"{name}_cover.png")
        return
    reel=SearchHistoryReel()
    print(f"duration {reel.mixer.NF/FPS:.3f}, end card {reel.endcard:.3f}",flush=True)
    print([(i+1,round(entry["start"],2),round(entry["end"],2))
           for i,entry in enumerate(reel.timeline)],flush=True)
    if args.preview:
        times=[entry["start"]+.60*(entry["end"]-entry["start"]) for entry in reel.timeline]
        times.extend([0,reel.starts[3]+.20,reel.price_at+.24,reel.starts[8]+.35,
                      reel.proof_at+.17,reel.endcard+.84])
        for i,t in enumerate(times,1):
            reel.frame(t).write_to_png(str(out/f"shot-{i:02d}.png"))
        cover(out/f"{name}_cover.png")
        return
    with TemporaryDirectory(prefix="render-reel020-",dir=out) as temp:
        wav_path=Path(temp)/"mix.wav"
        video_path=Path(temp)/f"{name}.mp4"
        reel.mix(str(wav_path))
        encode_video(reel,wav_path,video_path)
        subprocess.run(["ffmpeg","-hide_banner","-v","error","-xerror","-i",str(video_path),
                        "-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
        video_path.replace(out/video_path.name)
    cover(out/f"{name}_cover.png")
    save_srt(reel,out/f"{name}.srt")


if __name__=="__main__":
    main()
