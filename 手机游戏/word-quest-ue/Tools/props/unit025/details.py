"""Final scene-specific details and national flags for Unit 5."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from set_meshes import Mesh, Vector, RNG, sin, cos, pi, tau, math


def spacesuit():
    g=Mesh()
    g.box("white",(0,.177,1.15),(.469,.228,.687))
    g.lathe("white",(0,0,0),[(.743,.163),(.81,.24),(1,.241),(1.037,.246),(1.278,.283),
                              (1.4,.273),(1.467,.216),(1.49,.182)],32)
    g.oval("white",(0,0,1.655),(.244,.248,.241))
    g.oval("brass",(0,-.087,1.666),(.219,.211,.181))
    g.oval("ink",(0,-.121,1.67),(.211,.189,.166))
    for z,r in ((1.476,.202),(1.501,.201),(.947,.245)):
        g.ring("iron",(0,0,z),r,.018)
    for s in (-1,1):
        x=.145*s
        g.oval("white",(x,-.044,.086),(.128,.189,.085))
        g.lathe("white",(x,0,0),[(.052,.116),(.164,.113),(.291,.129),(.44,.108),
                                  (.529,.132),(.737,.136),(.848,.132)],24)
        for z in (.181,.323,.426,.48,.544,.639):
            g.ring("steel" if z<.3 else "white",(x,0,z),.126,.014)
        g.oval("white",(.278*s,0,1.334),(.129,.146,.158))
        a,b,c=(.29*s,0,1.338),(.366*s,0,1.075),(.393*s,-.118,.874)
        g.tube("white",a,b,.128,.107,24)
        g.tube("white",b,c,.106,.079,24)
        for i in range(6):
            g.ring("white",Vector(b).lerp(Vector(c),i*.14),.102-i*.003,.009)
        g.ring("red",c,.082,.016)
        g.oval("white",(.401*s,-.134,.802),(.081,.087,.115))
    g.box("steel",(0,-.269,1.164),(.278,.132,.235))
    g.box("ink",(0,-.342,1.199),(.198,.026,.099))
    for i in range(4):
        g.tube("red" if i==0 else "ebony",((i-1.5)*.05,-.33,1.097),((i-1.5)*.05,-.367,1.097),.017)
    g.export("spacesuit",.002)


def giraffe():
    g=Mesh()
    g.oval("rope",(0,0,1.557),(.767,.283,.438),0,34)
    g.oval("rope",(.429,0,1.646),(.336,.275,.417),0,32)
    start,end=Vector((.446,0,1.798)),Vector((1.04,0,3.027))
    g.tube("rope",start,end,.237,.099,32)
    g.oval("rope",(1.126,0,3.058),(.233,.145,.155),0,30)
    g.oval("rope",(1.277,0,2.998),(.221,.101,.101),0,28)
    g.oval("wood",(1.427,0,2.974),(.104,.093,.083))
    for side in (-1,1):
        g.oval("ebony",(1.178,.133*side,3.101),(.025,.019,.024))
        g.tube("rope",(1.071,.061*side,3.156),(1.031,.081*side,3.318),.026,.015)
        g.oval("wood",(1.031,.081*side,3.318),(.031,.031,.033))
        g.tube("rope",(1.028,.094*side,3.105),(.935,.229*side,3.188),.053,.017)
        for direction in (-1,1):
            hip=(.476*direction,.151*side,1.54)
            knee=(hip[0]+.044*side,.167*side,.661)
            ankle=(hip[0]+.1*side,.169*side,.07)
            g.tube("rope",hip,knee,.132,.047)
            g.oval("rope",knee,(.064,.059,.065))
            g.tube("rope",knee,ankle,.046,.035)
            g.oval("wood",(ankle[0]+.026,ankle[1],.048),(.079,.054,.051))
        for i in range(26):
            t=(i+.5)/26
            c=start.lerp(end,t)
            c.y=side*(.228-.134*t)
            c.x+=RNG.uniform(-.052,.052)
            g.oval("wood",c,(.034,.009,.05),.069,9)
        for i in range(36):
            t=tau*i/36
            r=RNG.uniform(.138,.915)
            c=(.737*r*cos(t),side*.282*math.sqrt(1-r*r),1.557+.413*r*sin(t))
            g.oval("wood",c,(.076,.012,.055),.133,10)
    g.tube("rope",(-.671,0,1.654),(-.819,0,.739),.018,.012)
    g.oval("wood",(-.819,0,.729),(.032,.032,.131))
    g.export("giraffe",0)


def star(g,x,z,r,mat="brass",offset=0):
    points=[]
    for j in range(10):
        t=offset+tau*j/10
        a=r*(.382 if j%2 else 1)
        points.append((x+a*sin(t),z+a*cos(t)))
    g.patch([[(sx,y,sz) for sx,sz in points] for y in (-.013,-.017)],mat)


def flag(code):
    g=Mesh()
    if code in ('cn','su'):
        g.box('red',(0,0,.3),(.9,.019,.6))
        if code=='cn':
            star(g,-.3,.45,.09)
            for x,z in ((-.15,.54),(-.09,.48),(-.09,.39),(-.15,.33)):
                star(g,x,z,.03,offset=math.atan2(-.3-x,.45-z))
        else:
            star(g,-.29,.523,.034)
            g.tube("brass",(-.353,-.016,.35),(-.269,-.016,.458),.01,n=6)
            g.tube("brass",(-.306,-.016,.471),(-.24,-.016,.427),.018,n=6)
            for i in range(15):
                a,b=pi*(.8*i/15-.55),pi*(.8*(i+1)/15-.55)
                g.tube("brass",(-.304+.079*cos(a),-.016,.432+.079*sin(a)),
                       (-.304+.079*cos(b),-.016,.432+.079*sin(b)),.009,n=6)
    if code=='jp':
        g.box('white',(0,0,.3),(.9,.019,.6))
        g.tube('red',(0,-.01,.3),(0,-.016,.3),.18,n=56)
    if code=='se':
        g.box("blue",(0,0,.3),(.9,.019,.6))
        g.box("brass",(-.114,-.011,.3),(.112,.004,.6))
        g.box("brass",(0,-.012,.3),(.9,.005,.119))
    if code=='us':
        for i in range(13):
            g.box("white" if i%2 else "red",(0,0,(i+.5)*.6/13),(.9,.019,.6/13))
        g.box("ink",(-.27,-.011,.43846),(.36,.004,.323))
        for j in range(9):
            for i in range(6-j%2):
                star(g,-.42+(i+.5*(j%2))*.06,.309+.0323*j,.012,"white")
    if code in ('de','nl','ru','in'):
        bands={'de':('brass','red','ebony'),'nl':('blue','white','red'),
               'ru':('red','blue','white'),'in':('green','white','amber')}
        for j,m in enumerate(bands[code]):
            g.box(m,(0,0,.1+.2*j),(.9,.019,.2))
        if code=='in':
            g.ring("ink",(0,-.013,.3),.08,.004,(0,1,0))
            for i in range(24):
                g.tube("ink",(0,-.013,.3),(.08*cos(i*tau/24),-.013,.3+.08*sin(i*tau/24)),.0016,n=6)
    g.export("flag_"+code,0)


spacesuit()
giraffe()
for country in ('cn','su','jp','se','us','de','nl','ru','in'):
    flag(country)
