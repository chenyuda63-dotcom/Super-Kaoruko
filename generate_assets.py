
# Original Berry Buddy vector artwork, MIT licensed.
from pathlib import Path
import math,sys
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QImage,QPainter,QColor,QPen,QBrush,QPainterPath,QIcon
from PySide6.QtWidgets import QApplication
ROOT=Path(__file__).parent/"assets"
W,H=384,416
FOLDERS=("idle","idle-smile","waving","running-left","running-right","clap","failed","waiting","study","study-smile","thinking","nap","head-pat","head-rub","cake","peek-left","peek-right","peek-top","peek-bottom")
def canvas(w=W,h=H):
    im=QImage(w,h,QImage.Format_ARGB32);im.fill(Qt.transparent)
    p=QPainter(im);p.setRenderHint(QPainter.Antialiasing);return im,p
def pen(p,c="#753c52",width=5):
    q=QPen(QColor(c),width);q.setCapStyle(Qt.RoundCap);q.setJoinStyle(Qt.RoundJoin);p.setPen(q)
def ellipse(p,x,y,w,h,c,outline=None):
    p.setBrush(QColor(c));pen(p,outline,4) if outline else p.setPen(Qt.NoPen);p.drawEllipse(QRectF(x,y,w,h))
def rect(p,x,y,w,h,c,r=10,outline=None):
    p.setBrush(QColor(c));pen(p,outline,4) if outline else p.setPen(Qt.NoPen);p.drawRoundedRect(QRectF(x,y,w,h),r,r)
def line(p,pts,c="#753c52",width=7):
    pen(p,c,width);p.setBrush(Qt.NoBrush)
    path=QPainterPath(QPointF(*pts[0]))
    for a,b in pts[1:]:path.lineTo(a,b)
    p.drawPath(path)
def curved(p,a,b,c,d,color="#753c52",width=5):
    path=QPainterPath(QPointF(*a));path.cubicTo(QPointF(*b),QPointF(*c),QPointF(*d));pen(p,color,width);p.setBrush(Qt.NoBrush);p.drawPath(path)
def berry(p,x,y,w,h,face=True,closed=False,smile=False,look=0):
    p.save();p.translate(x,y);p.scale(w/190,h/205)
    path=QPainterPath(QPointF(95,195));path.cubicTo(35,180,7,119,10,67);path.cubicTo(10,8,60,24,95,32);path.cubicTo(145,7,181,22,181,70);path.cubicTo(184,125,150,184,95,195);path.closeSubpath()
    pen(p,"#853d54",5);p.setBrush(QColor("#f47e91"));p.drawPath(path)
    ellipse(p,40,42,93,69,"#ffadba")
    for i,(sx,sy) in enumerate(((28,70),(153,64),(36,119),(146,124),(61,160),(118,161),(94,178))):
        ellipse(p,sx,sy,6,10,"#ffe0a4")
    leaf=QPainterPath(QPointF(95,38));leaf.cubicTo(58,33,45,9,36,9);leaf.cubicTo(67,0,85,5,96,24);leaf.cubicTo(100,1,124,-8,131,0);leaf.cubicTo(132,11,113,33,95,38);leaf.cubicTo(130,9,152,17,161,23);leaf.cubicTo(139,49,111,46,95,38)
    p.setBrush(QColor("#76bb91"));pen(p,"#467e63",4);p.drawPath(leaf)
    if face:
        for ex in (61,119):
            if closed:curved(p,(ex-12,93),(ex-6,81),(ex+6,81),(ex+12,93),width=6)
            else:
                ellipse(p,ex-10+look,79,20,29,"#5d3443")
                ellipse(p,ex-4+look,82,7,9,"#fff7ef")
        ellipse(p,31,110,25,11,"#ed627c");ellipse(p,135,110,25,11,"#ed627c")
        if smile:
            curved(p,(78,119),(86,139),(104,139),(112,119),width=5)
        else:curved(p,(87,120),(91,125),(99,125),(103,120),width=4)
    p.restore()
def cake(p,x,y,w=105,h=90,level=10):
    p.save();p.translate(x,y);p.scale(w/105,h/90)
    ellipse(p,0,65,105,22,"#f3d9e2","#a96e82")
    if level:
        wedge=QRectF(14,6,77,70)
        span=int(360*16*level/10);p.setPen(Qt.NoPen);p.setBrush(QColor("#e5b388"));p.drawPie(wedge,90*16,span)
        p.setBrush(QColor("#ffe5d2"));p.drawPie(QRectF(14,0,77,60),90*16,span)
        p.setBrush(QColor("#f4a6b0"));p.drawPie(QRectF(20,6,65,48),90*16,span)
        if level>=7:berry(p,43,5,23,26,False)
    else:
        for xx,yy in ((34,72),(51,70),(68,75)):ellipse(p,xx,yy,5,3,"#cf9278")
    p.restore()
def frame(folder,i):
    im,p=canvas();phase=i/24*math.tau;bob=2*math.sin(phase)
    edge=folder.startswith("peek-");closed=False
    smile=folder in ("idle-smile","head-pat","clap","study-smile","waving")
    if folder in ("idle","waiting","thinking"):closed=i in (8,9)
    if folder in ("idle-smile","head-pat","clap"):closed=7<=i<=15
    if folder=="nap":closed=True
    if edge:
        closed=i in (10,12,16) and i!=22
        # Hold frames 10/22 open; reaction frames selected by the manifest.
        if i==10 and folder!="peek-top":closed=False
        smile=closed
        # Center shifted across canvas boundary: body appears clipped by real desktop edge.
        cx={"peek-left":8,"peek-right":376,"peek-top":192,"peek-bottom":192}[folder]
        cy={"peek-left":195,"peek-right":195,"peek-top":25,"peek-bottom":405}[folder]
        if folder=="peek-left":cx-=max(0,4-i)*10
        if folder=="peek-right":cx+=max(0,4-i)*10
        if folder=="peek-top":cy-=max(0,3-i)*10
        if folder=="peek-bottom":cy+=max(0,4-i)*10
        berry(p,cx-95,cy-100,190,205,True,closed,smile)
        if folder in ("peek-left","peek-right"):
            x=0 if folder=="peek-left" else W-16
            for yy in (cy+5,cy+40):ellipse(p,x,yy,26,24,"#ffa6b3","#853d54")
        else:
            y=0 if folder=="peek-top" else H-20
            for xx in (cx-55,cx+32):ellipse(p,xx,y,30,27,"#ffa6b3","#853d54")
    else:
        y=80+bob;x=97
        if folder=="failed":y=120
        if folder=="nap":y=134
        if folder=="clap":y-=20*max(0,math.sin(phase))
        if folder.startswith("running"):y-=7*abs(math.sin(phase))
        # Stubby feet and flexible noodle arms, distinct fruit-shaped body.
        step=12*math.sin(phase) if folder.startswith("running") else 0
        ellipse(p,130-step,270,49,33,"#b65f77","#853d54");ellipse(p,205+step,270,49,33,"#b65f77","#853d54")
        if folder=="study" or folder=="study-smile":
            rect(p,65,249,254,64,"#eac5a7",10,"#a47c6d")
            rect(p,95,309,15,47,"#c99077",4);rect(p,275,309,15,47,"#c99077",4)
        if folder=="waving":
            curved(p,(260,y+115),(300,y+80),(295,y+35+12*math.sin(phase)),(302,y+38+12*math.sin(phase)),"#b65f77",15)
            ellipse(p,289,y+26+12*math.sin(phase),27,31,"#ffa6b3","#853d54")
        elif folder in ("head-pat","head-rub"):
            curved(p,(250,y+115),(294,y+85),(267,y+28),(244,y+26),"#b65f77",15)
            ellipse(p,231,y+15,28,29,"#ffa6b3","#853d54")
        elif folder in ("thinking","clap"):
            curved(p,(255,y+120),(270,y+160),(228,y+150),(216,y+130),"#b65f77",14)
            ellipse(p,205,y+117,27,27,"#ffa6b3","#853d54")
        else:
            curved(p,(258,y+113),(281,y+134),(277,y+163),(267,y+164),"#b65f77",13)
        curved(p,(124,y+115),(101,y+131),(105,y+153),(116,y+163),"#b65f77",13)
        berry(p,x,y,190,205,True,closed,smile,2 if folder=="running-right" else -2 if folder=="running-left" else 0)
        if folder.startswith("study"):
            rect(p,113,267,157,39,"#fff5dc",4,"#af886c")
            line(p,[(191,272),(191,303)],"#cfb29a",3)
            line(p,[(216+9*math.sin(phase),269),(233+9*math.sin(phase),285)],"#6f7f8d",5)
        if folder=="cake":cake(p,210,233,105,90,10)
        if folder=="nap":
            rect(p,75,295,235,35,"#e8c8d7",14)
            for k in range(3):line(p,[(280+k*17,85-k*15),(295+k*17,85-k*15),(280+k*17,98-k*15),(295+k*17,98-k*15)],"#98647c",3)
    p.end();return im
def generate():
    ROOT.mkdir(exist_ok=True)
    for folder in FOLDERS:
        out=ROOT/folder;out.mkdir(exist_ok=True)
        for i in range(24):
            assert frame(folder,i).save(str(out/f"{i:02d}.png"))
    out=ROOT/"cake-gauge";out.mkdir(exist_ok=True)
    for i in range(11):
        im,p=canvas();cake(p,12,44,360,310,i);p.end();assert im.save(str(out/f"{i:02d}.png"))
    im,p=canvas(128,128);berry(p,8,5,112,120,False);p.end();assert im.save(str(ROOT/"strawberry-token.png"))
    im,p=canvas(256,256);berry(p,18,8,220,235,True,False,True);p.end()
    assert im.save(str(ROOT/"berry-buddy.png"))
    assert im.save(str(ROOT/"berry-buddy.ico"),"ICO")
if __name__=="__main__":
    app=QApplication([]);generate()
