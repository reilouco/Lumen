from __future__ import annotations
from .policy import curve, POINTS, valid
from .preview import format_number,simulate

BG='#0c1018'
PANEL='#141c29'
FIELD='#202c3e'
HOVER='#2c3b50'
FG='#f0f5ff'
SOFT='#adbed5'
TEAL='#72edca'
AMBER='#ffc478'
EDGE='#354359'
BLUE='#98baff'
CORAL='#ff9584'


def draw_curve(c, temperature, scale):
    c.delete('all')
    w,h=c.winfo_width(),c.winfo_height()
    if w<120 or h<90:return
    q=scale
    x=lambda value:q(52)+(w-q(90))*(value-20)/65
    y=lambda value:h-q(32)-(h-q(62))*(value-40)/60
    text=lambda a,b,s,colour=SOFT,bold=False,anchor='center':c.create_text(a,b,text=s,
              fill=colour,font=('Segoe UI',-q(12),'bold' if bold else 'normal'),anchor=anchor)
    for pwm in [40,60,80,100]:
        c.create_line(x(20),y(pwm),x(85),y(pwm),fill=EDGE,dash=(3,5))
        text(x(20)-q(9),y(pwm),str(pwm)+'%',anchor='e')
    for deg in [20,30,40,55,70,85]:
        text(x(deg),h-q(13),f'{deg}°')
    pts=[(x(t),y(p)) for t,p in [(20,60),*POINTS,(85,100)]]
    c.create_polygon(pts+[(x(85),y(40)),(x(20),y(40))],fill='#153133')
    c.create_line(pts,width=q(3),fill=TEAL)
    for t,p in POINTS:
        xx,yy=x(t),y(p)
        c.create_oval(xx-q(5),yy-q(5),xx+q(5),yy+q(5),outline=TEAL,fill=BG,width=q(2))
        text(xx,yy-q(15),str(p)+'%',TEAL,True)
    if valid(temperature,5,115):
        t=max(20,min(85,temperature))
        xx,yy=x(t),y(curve(temperature))
        c.create_line(xx,yy,xx,y(40),fill=AMBER,width=q(2),dash=(3,3))
        c.create_oval(xx-q(4),yy-q(4),xx+q(4),yy+q(4),outline=BG,fill=AMBER,width=q(1))


def history(c,points,scale,focus=None):
    c.delete('all')
    w,h=c.winfo_width(),c.winfo_height()
    if w<120 or h<90 or not points:return
    q=scale
    duration=points[-1][0]
    x=lambda value:q(56)+(w-q(109))*value/duration
    y=lambda value:h-q(28)-(h-q(54))*value
    text=lambda a,b,s,colour=SOFT,anchor='center':c.create_text(a,b,text=s,fill=colour,
               font=('Segoe UI',-q(12)),anchor=anchor)
    for ratio in [0,.25,.5,.75,1]:
        c.create_line(x(0),y(ratio),x(duration),y(ratio),fill=EDGE,dash=(3,4))
        text(q(45),y(ratio),format_number(2000*ratio),BLUE,'e')
        text(w-q(44),y(ratio),str(round(100*ratio))+'%',TEAL,'w')
    for i in range(6):
        t=i*duration/5
        text(x(t),h-q(10),format_number(t,1)+' s')
    if focus:
        xx=x(focus)
        c.create_line(xx,q(22),xx,y(0),fill=AMBER,width=q(1),dash=(3,4))
        text(xx,q(11),'Falha simulada',AMBER)
    series=[(1,BLUE,2000),(2,TEAL,100)]
    if len(points[0])>3:series.append((3,CORAL,100))
    for k,color,base in series:
        opts={'dash':(q(5),q(4))} if k==3 else {}
        path=[]
        for p in points:
            if p[k] is None:
                if len(path)>1:c.create_line(path,fill=color,width=q(2),**opts)
                path=[]
                continue
            if k>=2 and path:path.append((x(p[0]),path[-1][1]))
            path.append((x(p[0]),y(min(1,p[k]/base))))
        if len(path)>1:c.create_line(path,fill=color,width=q(2),**opts)
