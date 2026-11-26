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
HEAD=["SIRF ₹500?!","GAMING RETIREMENT?","BUDGET NAHI!","MATLAB?!","GAMES FROM ₹99","PAISA BACHAAO!","CHECK YOUR PC","VISIT OUR WEBSITE","BUDGET CHHOTA"]
EXPR=["shock","normal","smirk","shock","smirk","excited","normal","smirk","excited"]
def frame(t):
    surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(surf)
    i=max([0]+[j for j,s in enumerate(starts) if s<=t])
    u=t-starts[i]; sp=tl[i]["spk"]
    if t>=endcard:
        bokeh_bg(c,t,"#302066","#100B25",seed=8,tint=(1,0.8,1))
        paint_text(c,"CHEAP PC GAMES STORE",W/2,430,70,font="LuckiestGuy.ttf")
        paint_text(c,"GAMES FROM ₹99",W/2,670,105,font="Baloo2.ttf",fill=(255,210,63))
        paint_text(c,"cheappcgames.in.net",W/2,900,65,font="Baloo2.ttf")
        for j,k in enumerate(("golu","raju","nikki")):
            draw_character(c,k,220+j*320,1300+8*math.sin(t*8+j),0.68,expr="normal",t=t)
    else:
        palettes=[("#4A195E","#180C30"),("#9B1755","#310D38"),("#14564F","#111E38")]
        a,b=palettes[{"golu":0,"nikki":1,"raju":2}[sp]]
        if i in (0,2,4,8): burst_bg(c,t,c1=a,c2=b,cy=700)
        else: bokeh_bg(c,t,a,b,seed=i+3)
        paint_text(c,HEAD[i],W/2,380,85,scale=max(0.01,ease_out_back(u/0.28)),font="LuckiestGuy.ttf",fill=(255,230,90))
        y=970+8*math.sin(t*7)
        draw_character(c,sp,W/2,y,1.23,mouth=mx.mouth(sp,t),expr=EXPR[i],t=t,arm=("head","head") if i in (0,3) else ("down","point"),blink=(t%3.4<0.1))
        if i==0: money_note(c,820,650,0.9,t=t,amount="₹500")
        if i==4: paint_text(c,"₹99",W/2,600,130,font="Baloo2.ttf",fill=(255,210,63),glow=(255,170,30))
        if i==6: icon_sysreq(c,820,650,0.8)
        if i==8: confetti(c,t,starts[8],n=65)
        caption(c,tl,t,cy=1430,size=78)
        flash(c,t,starts,dur=0.08)
    vignette(c)
    logo_badge(c,t)
    return surf
if __name__=="__main__":
    frame(starts[0]+0.7).write_to_png("out/reel013_thumbnail.png")
    if "--preview" in sys.argv:
        for i,t in enumerate(starts): frame(t+0.5).write_to_png(f"out/reel013_scene_{i+1}.png")
    else: encode(frame,mx.NF,"out/reel013_mix.wav",OUT)
