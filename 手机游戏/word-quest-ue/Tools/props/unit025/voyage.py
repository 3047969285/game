"""Zheng He scenes - local geometry library for Blender 4.5."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from set_meshes import Mesh, Vector, RNG, sin, cos, pi, tau, math


def sail(g,base,w,h,cloth,slant,western):
    def pt(a,b):
        step = .63 + .37*sin(pi*b*.76+.35)
        x = (a-.5)*w*(1 if western else step)
        bow = (1-(2*a-1)**2)*.103*w
        return Vector(base)+Vector((x,slant*x-bow+.018*w*sin(6.5*pi*b),h*b+.089*x))
    rows = []
    for j in range(49):
        front=[pt(i/20,j/48) for i in range(21)]
        rows.append(front+[v+Vector((0,.028,0)) for v in reversed(front)])
    g.patch(rows,cloth,smooth=True)
    for j in range(2 if western else 8):
        b=j if western else j/7
        for i in range(8):
            a0=pt(i/8,b)
            a1=pt((i+1)/8,b)
            g.tube('wood',a0,a1,min(.048,w*.009),n=8)
    for a in (0,1):
        for j in range(8):
            g.tube('rope',pt(a,j/8),pt(a,(j+1)/8),w*.004,n=6)


def hull(g,w,d,h,damaged):
    def point(t,f,z):
        rim = max(.09,(1-abs(t)**3)**.56)*(.94+.08*t)
        return (w*.5*rim*f,t*d*.5,h*z+max(abs(t)-.73,0)**2*h*2.25)
    steps = [i/27 for i in range(-27,28)]
    profile = [(-.08,.01),(-.5,.12),(-.85,.45),(-1,.98),(-1,1),(1,1),
               (1,.98),(.85,.45),(.5,.12),(.08,.01)]
    g.patch([[point(t,f,z) for f,z in profile] for t in steps],"wood")
    for side in (-1,1):
        for z,f in ((.46,.86),(.7,.93),(.98,1.003),(1.19,1)):
            for a,b in zip(steps,steps[1:]):
                if damaged and z>.95 and .0<a<.64:
                    continue
                g.tube("brass" if .6<z<.8 else "oak",
                       point(a,f*side,z),point(b,f*side,z),.016*h,n=8)
        for i,t in enumerate(steps[::2]):
            if damaged and 0<t<.7:
                continue
            g.tube("oak",point(t,side,.97),point(t,side,1.19),.014*h,n=8)
            if i%2==0 and abs(t)<.75:
                x,y,z=point(t,side*.97,.819)
                g.tube("ebony",(x,y,z),(x+side*.089,y,z),h*.047,n=16)
                g.ring("brass",(x+side*.09,y,z),h*.047,h*.007,(1,0,0),20)
    for i in range(-12,13):
        x = w*i/27
        y = d*.5*max(.02,1-(abs(x/w)*2.17)**1.78)**(1/3)
        g.box('oak',(x,0,h-.007*h),(w/27.3,y*1.91,.017*h))


def ship(name,w,d,height,deck,count):
    g = Mesh()
    damaged = name=="wrecked_junk"
    western = name=="caravel_ship"
    hull(g,w,d,deck,damaged)
    for j in range(count):
        lateral = .143*w*(1 if j%2 else -1) if count>3 else 0
        y = d*((j+.5)/count-.5)*.81
        top = deck+(height-deck)*(.71+.29*sin(pi*(j+1)/(count+1)))
        if damaged and j%2==0:
            top *= .46
        g.tube("wood",(lateral,y,deck),(lateral,y,top),w*.018,w*.009,24)
        for side in (-1,1):
            anchor = (w*.355*side,y+.1*w,deck+.04)
            g.tube("rope",anchor,(lateral,y,top*.96),w*.0028,n=6)
        if top > deck*1.39:
            cloth = "linen" if western else ("wine" if j%2==0 else "red")
            low = deck+(top-deck)*.159
            if western:
                sail(g,(lateral,y,low),w*1.09,(top-low)*.47,cloth,-.18,True)
                low+=(top-low)*.485
            sail(g,(lateral,y,low),w*(.79 if western else .92),(top-low)*.925,cloth,.19,western)
        g.tube("rope",(lateral,y,top),(0,d*.475,deck*1.14),w*.0023,n=6)
    if count>1:
        for k in range(2 if count>2 else 1):
            width, depth = w*(.71-.123*k),d*(.15-.025*k)
            x,y,z = 0,d*.255,deck*(1+.36*k)
            g.box("red",(x,y,z+deck*.17),(width,depth,deck*.34))
            for side in (-1,1):
                for i in range(-3,4):
                    g.box("ebony",(i*width/8,y+side*depth*.5,z+deck*.2),
                          (width*.085,.038,deck*.145))
                g.box("wood",(x,y+side*depth*.5,z+.33*deck),(width*1.08,depth*.15,.11))
            g.box("iron",(x,y,z+.35*deck),(width*1.12,depth*1.14,deck*.053))
    g.export(name,.004)


def shipyard():
    g = Mesh()
    for x in range(-6,7,2):
        for y in (-1.95,1.95):
            g.tube("wood",(x,y,0),(x,y,9),.093,n=10)
            for z in range(0,9,2):
                g.tube("oak",(x,-2,z+.8),(x,2,z+.8),.065,n=8)
                if x<6:
                    g.tube("oak",(x,y,z+.71),(x+2,y,z+2.13),.056,n=8)
    for z in (2.84,4.84,6.84):
        for y in (-1.88,1.88):
            g.tube("wood",(-6,y,z+.85),(6,y,z+.85),.054)
            for j in (-.22,0,.22):
                g.box("oak",(0,y+j,z),(12.35,.209,.107))
    g.export("shipyard_scaffold",.008)
    g = Mesh()
    for i in range(23):
        y = -4.84+i*.44
        for sign in (-1,1):
            bottom = (0,y,.16)
            for j in range(1,9):
                p = (sign*1.69*sin(pi*j/17),y,.16+3.73*(j/8)**1.71)
                g.tube("wood",bottom,p,.103,n=8)
                bottom = p
    for sign in (-1,1):
        for j in range(13 if sign<0 else 5):
            t = j/13
            x = sign*1.76*sin(pi*t*.5)
            g.box("oak",(x,0,.15+3.8*t**1.74),(.099,10,.27))
    g.box("wood",(0,0,.119),(.3,10.3,.238))
    g.export("hull_section",.008)
    g = Mesh()
    for side in (-1,1):
        g.box("stone",(0,side*1.83,.75),(14,.34,1.5))
        for i in range(-6,7,2):
            g.box("wood",(i,side*1.57,.82),(.24,.23,1.64))
            g.tube("oak",(i,side*.45,.095),(i,side*1.65,1.4),.091,n=8)
    for i in range(-6,7):
        g.box("oak",(i,0,.073),(.263,3.3,.146))
    g.export("dry_dock",.019)


def pavilion():
    g = Mesh()
    for x in (-3,-1,1,3):
        for y in (-1.7,1.7):
            g.tube("red",(x,y,0),(x,y,3.64),.142,n=24)
            for z,m,r in ((.005,"stone",.265),(.211,"brass",.187),(3.1,"brass",.18),(3.28,"teal",.24)):
                g.tube(m,(x,y,z),(x,y,z+.137),r,n=24)
            for sign in (-1,1):
                g.tube("teal",(x,y,2.85),(x+sign*.615,y,3.53),.079,n=8)
    for y in (-1.72,1.72):
        g.box("wood",(0,y,3.55),(7.46,.26,.31))
        g.box("brass",(0,y,3.42),(7.5,.284,.045))
    for side in (-1,1):
        for j in range(69):
            x = (j-34)*.115
            a = x,0,5.12
            for i in range(1,9):
                u = i/8
                b = x,side*2.58*u,3.64+1.48*(1-u)**2+.69*(abs(x)/3.91)**5*u
                g.tube("brass" if j%3==0 else "rust",a,b,.079,n=10)
                a=b
    g.tube("brass",(-4,0,5.12),(4,0,5.12),.133)
    g.export("imperial_pavilion",.008)
    g = Mesh()
    g.box("brick",(0,0,1.74),(14,1.25,3.48))
    for y in (-.51,.51):
        g.box("stone",(0,y,3.47),(14.09,.39,.123))
        for i in range(-9,10):
            g.box("brick",(i*.72,y,3.72),(.39,.265,.42))
            g.box("stone",(i*.72,y,3.95),(.44,.31,.069))
    g.export("great_wall_segment",.016)


def warehouse():
    g = Mesh()
    for x in (-1.45,1.45):
        g.box("stone",(x,0,1.08),(.175,3.1,2.16))
    for side in (-1,1):
        for x in (-.918,.918):
            g.box("stone",(x,side*1.44,1.08),(1.015,.167,2.16))
        g.box("wood",(0,side*1.44,1.976),(1.06,.23,.21))
    for i in range(16):
        g.box("oak",((i-7.5)*.201,0,2.185),(.189,3.43,.15))
    g.box("plaster",(0,0,2.337),(3.29,3.39,.174))
    g.export("stone_hut",.023)
    g=Mesh()
    for j in range(8):
        g.box("oak",((j-3.5)*.112,0,.38),(.109,.724,.726))
    for side in (-1,1):
        for z in (.063,.71):
            g.box("wood",(0,side*.385,z),(.983,.055,.092))
            g.box("wood",(side*.475,0,z),(.057,.745,.092))
        for x in (-.373,.373):
            g.box("wood",(x,side*.389,.388),(.089,.051,.76))
            for z in (.064,.692):
                g.tube("iron",(x,side*.396,z),(x,side*.419,z),.012,n=10)
        g.tube("wood",(-.378,side*.385,.123),(.378,side*.385,.654),.046,n=5)
    g.export("cargo_crate")
    g=Mesh()
    for j in range(8):
        for side in (-1,1):
            for x,y in ((side*.98,(j-3.5)*.16),((j-3.5)*.27,side*.568)):
                g.tube("iron",(x,y,.052),(x,y,1.8),.021)
    for z in (.052,1.735):
        g.box("wood",(0,0,z),(2.06,1.22,.104))
    g.export("animal_cage")
    g=Mesh()
    for i in range(4):
        x,y = ((i%2-.5)*.19,(i//2-.5)*.184)
        g.tube(["wine","teal","brass","linen"][i],(x,y,0),(x,y,.252),.093,n=40)
        for z in (.04,.209):
            g.ring("brass",(x,y,z),.093,.006)
    g.export("silk_bolt",.002)


def merchant():
    g=Mesh()
    g.lathe("wood",(0,0,0),[(0,.246),(.115,.285),(.35,.312),(.58,.283),(.7,.246)])
    for z in (.054,.204,.51,.645):
        g.tube("iron",(0,0,z-.017),(0,0,z+.017),.255+.059*sin(pi*z/.7),n=44)
    g.tube("brass",(.123,0,.697),(.123,0,.719),.041)
    g.export("gunpowder_barrel")
    g=Mesh()
    g.lathe("brass",(0,0,0),[(0,.1),(.012,.108),(.04,.108),(.054,.099)])
    g.tube("linen",(0,0,.054),(0,0,.056),.091,n=52)
    for i in range(32):
        a=tau*i/32
        g.tube("ebony",(.076*cos(a),.076*sin(a),.056),(.089*cos(a),.089*sin(a),.056),.0013,n=6)
    for s,c in ((1,"red"),(-1,"iron")):
        g.tube(c,(0,0,.06),(.04*s,.068*s,.06),.008,.0005,8)
    g.export("compass_instrument",.0004)
    g=Mesh()
    g.lathe("linen",(0,0,0),[(0,.182),(.061,.212),(.205,.214),(.293,.191),(.316,.201)])
    g.ring("rope",(0,0,.299),.198,.009)
    for i in range(75):
        x,y=RNG.uniform(-.116,.116),RNG.uniform(-.116,.116)
        g.oval("rust",(x,y,.316),(.021,.021,.016),.1,8)
    g.export("spice_sack",.001)


def land(name):
    g=Mesh()
    water=name=='sea_water'
    terrain=name in ('mars_surface','moon_surface')
    mat={'sea_water':'sea','moon_surface':'lunar','mars_surface':'rust','sand_beach':'sand'}[name]
    w,d = (56,88) if water else (52,54) if terrain else (20,9)
    n = 196 if water else 139
    rows=[]
    for j in range(n+1):
        row=[]
        for i in range(n+1):
            x,y=(i/n-.5)*w,(j/n-.5)*d
            if water:
                z = .091*sin(x*.84+y*.241)+.061*cos(y*1.25+x*.36)+.032*sin(y*3.1+x*.6)
            else:
                amp = max(0,min(1,(max(abs(x),abs(y))-7)/8)) if terrain else 0
                z = RNG.uniform(-.009,.012)+amp*(.82+.5*cos(y)*sin(x*.68)+.76*sin(x*.4+y*.3))
            row.append((x,y,z))
        rows.append(row)
    g.patch(rows,mat,loop=False,close=False,smooth=True)
    if not water:
        for _ in range(458 if terrain else 89):
            x,y=RNG.uniform(-w*.49,w*.49),RNG.uniform(-d*.49,d*.49)
            radius=RNG.uniform(.018,.082) if max(abs(x),abs(y))<7 else RNG.uniform(.075,.82)
            g.oval(mat,(x,y,0),(radius*1.5,radius,radius*.73),.243,8)
    g.export(name,0)


def rocks():
    for name,w,d,h,n in (('reef_rocks',10,3,.66,98),('ballast_stones',1.2,.8,.58,44),
                         ('shard_pile',.8,.6,.041,35),('meteorite',.6,.6,.5,1),
                         ('lunar_rock_sample',.2,.15,.1,1),('mars_rock',1,.8,.6,1)):
        g=Mesh()
        for i in range(n):
            x,y = RNG.uniform(-.45,.45),RNG.uniform(-.45,.45)
            r=RNG.uniform(.057,.179)
            mat = 'rust' if name=='mars_rock' else 'stone'
            if n==1:
                g.oval(mat,(0,0,h*.37),(w*.491,d*.48,h*.52),.22,24)
            elif name=='shard_pile':
                g.box("white" if i%4 else "blue",(x*w,y*d,.011),(.073,.046,.015),i)
            else:
                z=h*(.26-.3*math.hypot(x,y))
                g.oval(mat,(x*w,y*d,z),(r*min(4,w),r*d,h*.54),.214,10)
        g.export(name,.001)
    g=Mesh()
    rows=[]
    for i in range(15):
        t=i/14
        row=[]
        for j in range(116):
            a=tau*j/116
            r=2+2.4*t+.153*sin(7*a)
            z=1.05*(sin(t*pi)**1.85)*(.85+.19*sin(6*a)+.14*cos(13*a))+RNG.uniform(-.073,.073)
            row.append((r*cos(a),r*sin(a),z))
        rows.append(row)
    g.patch(rows,"lunar",close=False,smooth=True)
    g.export("crater_rim",0)


for args in (("treasure_ship",9,30,26,4,5),("supply_ship",6,16,12,2.7,3),
             ("caravel_ship",5.5,16,15,4,3),("wrecked_junk",5,16,8,2.4,3),
             ("patrol_boat",2.5,7,3,.81,1)):
    ship(*args)
shipyard()
pavilion()
warehouse()
merchant()
for name in ("sea_water","moon_surface","mars_surface","sand_beach"):
    land(name)
rocks()
