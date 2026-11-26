"""CPGS trial reel 013 — budget gaming. Run from repository root."""
import os, sys, math
import cairo
sys.path.insert(0, os.path.dirname(__file__))
import draw
from draw import *
from reelkit import *
import sfx
# Portable font fallback for non-Claude hosts.
if not os.path.exists(draw.FONTS+"LuckiestGuy.ttf"):
    from PIL import ImageFont
    original=ImageFont.truetype
    def portable(font,*a,**kw):
        if not os.path.exists(str(font)):
            font="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        return original(font,*a,**kw)
    ImageFont.truetype=portable
LINES=[
("01","golu",["BHAI! MERE PAAS","GAMING KE LIYE","SIRF *500 RUPEES* HAIN!"]),
("02","nikki",["TOH? GAMING","RETIREMENT LE RAHA","HAI KYA?"]),
("03","raju",["PROBLEM TERA","BUDGET NAHI,","GAME KHAREEDNE KA","TAREEKA HAI!"]),
("04","golu",["*MATLAB?!*"]),
("05","raju",["CHEAP PC GAMES STORE","PE PC GAMES","*99 RUPEES* SE","START HOTE HAIN!"]),
("06","golu",["AREY! MAIN TOH","EK GAME KE LIYE","PAISA JOD RAHA THA!"]),
("07","nikki",["PEHLE APNE PC KI","REQUIREMENTS CHECK KAR,","PHIR BUDGET KE HISAAB SE","GAME CHOOSE KAR!"]),
("08","raju",["VISIT KARO","CHEAPPCGAMES.IN.NET","AUR GAME KI COMPLETE","DETAILS CHECK KARO!"]),
("09","golu",["BUDGET CHHOTA,","*GAMING BADI!*"])]
OUT="out/reel013.mp4"
os.makedirs("out",exist_ok=True)
tl=build_timeline("audio/reel013",LINES,{},lead=0.3,default_gap=0.12)
endcard=tl[-1]["end"]+0.45
end=endcard+3.5
mx=Mixer(tl,end,["golu","raju","nikki"])
starts=[ln["start"] for ln in tl]
for i,t in enumerate(starts):
    mx.add(sfx.boom() if i in (0,2,4,8) else sfx.whoosh(),max(0,t-0.08),0.7)
mx.add(sfx.chaching(),starts[4]+0.3,0.6)
mx.render("out/reel013_mix.wav",music_gain=0.35)
# Scene-specific art direction, using the original character primitives.
from PIL import Image
def headline(c,text,y=330,size=100,col=(255,230,90),scale=1,rot=0):
    paint_text(c,text,W/2,y,size,scale=scale,fill=col,stroke=(35,12,55),font="LuckiestGuy.ttf",glow=(255,65,145),rot=rot)
def panel(c,x,y,w,h,col):
    rrect(c,x,y,w,h,32); c.set_source_rgb(*hexc("#14162D")); c.fill_preserve()
    c.set_source_rgb(*hexc(col)); c.set_line_width(6); c.stroke()
def room(c,t):
    bokeh_bg(c,t,"#302065","#101126",seed=13,tint=(0.6,0.7,1))
    for x in (50,1030):
        c.set_source_rgba(.35,.55,1,.35); c.rectangle(x,290,12,950); c.fill()
    for j in range(2):
        y=580+j*260
        rrect(c,45,y,245,20,6); fill_stroke(c,hexc("#754B63"),4)
        for k in range(3):
            game_tile(c,65+k*70,y-104,58,100,k+j*3)
    c.rectangle(0,1310,W,610); c.set_source_rgb(*hexc("#17152F")); c.fill()
def desk(c):
    rrect(c,-20,1250,W+40,125,18); fill_stroke(c,hexc("#80516B"),7)
    for k in range(14):
        rrect(c,380+k*23,1270,18,13,3); c.set_source_rgb(.3,.75,.95); c.fill()
def actor(c,k,x,y,s,t,expr="normal",arm="down",look=(0,0)):
    draw_character(c,k,x,y+5*math.sin(t*8+x),s,mouth=mx.mouth(k,t),expr=expr,t=t,arm=arm,look=look,blink=((t+x*.001)%3.3<.1))
def pop(u,delay=0):
    return max(.01,ease_out_back((u-delay)/.30))
def chip(c,text,x,y,size,col):
    paint_text(c,text,x,y,size,fill=(255,255,255),stroke=hexc(col),sw=0,font="Baloo2.ttf",box=hexc(col),pad=14)
def screen(c,x,y,w,h,t):
    c.set_source_rgb(*hexc("#101427")); c.rectangle(x,y,w,h); c.fill()
    for j in range(4):
        game_tile(c,x+15+j*(w-25)/4,y+30,(w-60)/4,h-65,j,glow=.5 if j==int(t*2)%4 else 0)
def site_surface():
    im=Image.open("shots/site003/home_hi.png").convert("RGBA")
    im.thumbnail((900,18000))
    a=np.array(im).astype(np.float32); al=a[:,:,3:4]/255
    b=np.ascontiguousarray(np.dstack([a[:,:,2:3]*al,a[:,:,1:2]*al,a[:,:,0:1]*al,a[:,:,3:4]]).astype(np.uint8))
    return cairo.ImageSurface.create_for_data(b,cairo.FORMAT_ARGB32,im.width,im.height,im.width*4),b
SITE=site_surface()
def website(c,t,u):
    panel(c,65,410,950,865,"#59D9FF")
    c.save(); rrect(c,85,465,910,790,22); c.clip()
    im=SITE[0]; scroll=max(0,min(im.get_height()-790,u*400))
    c.set_source_surface(im,90,465-scroll); c.paint(); c.restore()
    chip(c,"cheappcgames.in.net",540,428,42,"#452A83")
def frame(t):
    surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(surf)
    i=max([0]+[j for j,s in enumerate(starts) if s<=t]); u=max(0,t-starts[i])
    if t<endcard:
        z=1+.035*(1-ease_out(u/.35)); c.translate(W/2,H/2); c.scale(z,z); c.translate(-W/2,-H/2)
    if t>=endcard:
        bokeh_bg(c,t,"#422269","#0B122C",seed=8,tint=(1,.8,1))
        backlight(c,540,810,650,(1,.55,.2),.27)
        headline(c,"BUDGET CHHOTA",370,86)
        headline(c,"GAMING BADI!",490,112,(255,255,255))
        panel(c,80,625,920,230,"#FFD23F")
        paint_text(c,"GAMES FROM ₹99",540,740,106,font="Baloo2.ttf",fill=(255,210,63))
        chip(c,"cheappcgames.in.net",540,980,65,"#51338F")
        for j,k in enumerate(("nikki","golu","raju")): actor(c,k,175+j*365,1320,.85,t,"happy",("cheer","thumbs"))
        confetti(c,t,endcard,n=60)
    elif i==0:
        room(c,t); draw_monitor(c,740,750,480,310,t,lambda ctx,x,y,w,h: screen(ctx,x,y,w,h,t))
        actor(c,"golu",280,875,1.35,t,"shock",("head","head"),(1,0))
        desk(c); draw_wallet(c,740,1080,.95,open_amt=.85,t=t)
        money_note(c,740,890,.85,rot=-.16,t=t,amount="₹500")
        headline(c,"GAMING BUDGET?",330,93,scale=pop(u))
        headline(c,"SIRF ₹500?!",460,128,scale=pop(u,.18),rot=-.035)
    elif i==1:
        room(c,t)
        actor(c,"golu",240,990,.94,t,"sad",("down","shrug"),(1,0))
        actor(c,"nikki",770,860,1.28,t,"smirk",("point","hip"),(-1,0))
        headline(c,"RETIREMENT?!",365,113,(255,255,255),pop(u),.03)
        chip(c,"GAME OVER?",540,555,54,"#B92656")
    elif i==2:
        burst_bg(c,t,c1="#4332A2",c2="#191040",cy=730,speed=.12)
        headline(c,"PROBLEM BUDGET",330,88,scale=pop(u))
        headline(c,"NAHI!",455,150,(255,255,255),pop(u,.18),-.04)
        actor(c,"raju",690,840,1.27,t,"smirk",("up","point"),(-1,0))
        actor(c,"golu",205,1130,.8,t,"shock",("head","head"),(1,-.3))
        money_note(c,250,650,.85,t=t,amount="₹500")
        chip(c,"BUY SMART",540,650,48,"#247F72")
    elif i==3:
        burst_bg(c,t,c1="#FFB82E",c2="#E65A31",cy=800,speed=.2)
        actor(c,"golu",540,880,1.48,t,"shock",("head","head"))
        headline(c,"MATLAB?!",350,150,(255,255,255),pop(u),-.05)
        for j in range(4):
            paint_text(c,"?",120+j*280,650+65*math.sin(t*5+j),95,font="LuckiestGuy.ttf",fill=(255,255,255))
    elif i==4:
        bokeh_bg(c,t,"#134F63","#10132B",seed=7,tint=(.3,1,.7))
        headline(c,"PC GAMES",330,108,scale=pop(u))
        panel(c,80,455,920,390,"#55E7CA")
        for j in range(4):
            game_tile(c,110+j*220,490,195,305,j+4,glow=.7)
        actor(c,"raju",760,1130,.92,t,"smirk",("point","thumbs"),(-1,-.2))
        actor(c,"golu",190,1170,.78,t,"excited",("cheer","cheer"),(1,0))
        paint_text(c,"FROM ₹99",540,920,132,scale=pop(u,.45),font="Baloo2.ttf",fill=(255,225,90),stroke=(36,20,0),glow=(255,180,20))
    elif i==5:
        room(c,t)
        actor(c,"golu",410,830,1.35,t,"excited",("thumbs","up"))
        actor(c,"raju",885,1100,.75,t,"smirk",("down","thumbs"),(-1,0))
        for j in range(5): money_note(c,780+90*math.sin(t*2+j),590+j*95,.52,rot=.2*math.sin(j+t),t=t)
        headline(c,"PAISA BACHAAO!",350,98,scale=pop(u))
        confetti(c,t,starts[5],n=35,dur=2)
    elif i==6:
        bokeh_bg(c,t,"#64264F","#17152D",seed=11,tint=(1,.6,.8))
        headline(c,"PEHLE CHECK KAR!",330,86,scale=pop(u))
        for j,(label,ic) in enumerate([("PC REQUIREMENTS",icon_sysreq),("PLATFORM / EDITION",icon_platform),("ACCESS CONDITIONS",icon_key)]):
            check_card(c,j+1,label,ic,540,535+j*210,pop(u,j*.45)*.88,t,(.4,.9,.8),checked=u>j*.45+.5,w=930,h=175)
        actor(c,"nikki",540,1210,.82,t,"normal",("hip","point"))
    elif i==7:
        bokeh_bg(c,t,"#32256A","#10182C",seed=9,tint=(.6,.8,1))
        headline(c,"EXPLORE THE STORE",325,72,scale=pop(u))
        website(c,t,u)
        actor(c,"raju",190,1270,.64,t,"smirk",("thumbs","point"))
        chip(c,"CHECK GAME DETAILS",670,1300,40,"#247F72")
    elif i==8:
        burst_bg(c,t,c1="#FFC43D",c2="#EE6C3D",cy=760,speed=.2)
        headline(c,"BUDGET CHHOTA",330,95,(255,255,255),pop(u))
        headline(c,"GAMING BADI!",470,110,(255,255,255),pop(u,.2))
        actor(c,"nikki",155,1150,.78,t,"happy",("cheer","down"))
        actor(c,"raju",925,1150,.78,t,"smirk",("down","cheer"))
        actor(c,"golu",540,910,1.25,t,"excited",("thumbs","pad"))
        shades(c,540,900,1.25)
        confetti(c,t,starts[8],n=85)
    if t<endcard:
        c.identity_matrix()
        caption(c,tl,t,cy=1440,size=73)
        flash(c,t,starts,dur=.07)
    vignette(c); logo_badge(c,t)
    return surf
if __name__=="__main__":
    frame(starts[0]+.8).write_to_png("out/reel013_thumbnail.png")
    if "--preview" in sys.argv:
        for i,t in enumerate(starts): frame(min(t+.7,tl[i]["end"]-.03)).write_to_png(f"out/reel013_scene_{i+1}.png")
    else: encode(frame,mx.NF,"out/reel013_mix.wav",OUT)
