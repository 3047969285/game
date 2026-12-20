"""Space flight and observation exhibits. Run with Blender 4.5."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from set_meshes import Mesh, Vector, RNG, sin, cos, pi, tau, math, solar, dish


def spacecraft():
    g=Mesh()
    g.lathe("white",(0,0,2.1),[(-8.3,1.38),(-7.8,1.88),(-7.7,2.1),(-1.5,2.1),
                                      (.34,1.6),(5.73,1.6),(6.15,1.1),(6.46,1.15)],64,(1,0,0))
    g.oval("white",(6.84,0,2.1),(1.33,1.39,1.36))
    for x,r in ((-8,1.73),(-7.56,2.1),(-1.63,2.1),(.31,1.62),(2.1,1.6),(5.7,1.605)):
        g.ring("iron",(x,0,2.1),r,.068,(1,0,0))
        g.ring("chrome",(x+.105,0,2.1),r,.056,(1,0,0))
    for i in range(14):
        t=tau*i/14
        p = Vector((0,cos(t),sin(t)))
        g.tube("steel",Vector((-7.42,0,2.1))+p*2.1,Vector((-1.8,0,2.1))+p*2.1,.047)
        g.tube("steel",Vector((.5,0,2.1))+p*1.6,Vector((5.36,0,2.1))+p*1.6,.034)
    for i in range(4):
        v=Vector((0,cos(tau*i/4),sin(tau*i/4)))
        c=Vector((6.81,0,2.1))
        g.tube("steel",c,c+v*1.6,.69,n=40)
        g.tube("ink",c+v*1.59,c+v*1.63,.494,n=40)
        g.ring("brass",c+v*1.61,.54,.053,v)
    for side in (-1,1):
        g.box("brass",(-5,side*2.09,2.1),(3.4,.3,.73))
        g.box("ink",(-5,side*2.25,2.1),(3.1,.062,.52))
        for x in (-6,-5,-4):
            g.box("steel",(x,side*2.3,2.1),(.037,.037,.53))
    g.export("tiangong_core",.012)
    g=Mesh()
    for i in range(15):
        a = (i-7)*pi/16
        x,y = 1.21*sin(a),1.21*cos(a)
        g.box("white" if i%4 else "steel",(x,y,1.2),(.251,.118,2.4),-a)
        g.tube("iron",(x*.932,y*.932,.02),(x*.932,y*.932,2.33),.021)
    for z in (.12,2.33):
        g.ring("steel",(0,0,z),1.17,.069)
    for z in (.43,1.3):
        g.box("iron",(0,1.065,z),(1.38,.082,.44))
        for j in range(9):
            g.box("screen" if j%2 else "amber",((j-4)*.138,1.013,z),(.09,.023,.061))
    g.export("spacecraft_cabin")


def stations():
    for name,count in (("moon_outpost",1),("lunar_base",2)):
        g=Mesh()
        for k in range(count):
            x=k*5.75-(count-1)*2.875
            g.lathe("white",(x,0,1.59),[(-2.19,.64),(-1.78,1.07),(-1.57,1.24),
                        (1.57,1.24),(1.78,1.07),(2.19,.64)],48,(0,1,0))
            for y in (-1.55,-.84,0,.84,1.55):
                g.ring("steel",(x,y,1.59),1.24,.077,(0,1,0))
            for side in (-1,1):
                for y in (-1.48,1.48):
                    g.tube("chrome",(x+.74*side,y,1.21),(x+1.245*side,y,0),.078)
                    g.tube("iron",(x+1.245*side,y,0),(x+1.245*side,y,.09),.259)
                g.tube("steel",(x+side,0,1.65),(x+2.95*side,0,1.65),.38)
                solar(g,x+2.28*side,0,1.88,1.715,3.12,7,11)
            g.tube("iron",(x,-2.24,1.59),(x,-2.16,1.59),.572,n=40)
            g.ring("brass",(x,-2.25,1.59),.478,.046,(0,1,0))
            g.tube("chrome",(x,0,2.61),(x,0,3.46),.065)
            dish(g,(x,0,3.31),.471,(.39,-.64,.82))
        g.export(name)


def optics():
    g=Mesh()
    g.tube("stone",(0,0,0),(0,0,1.3),2.02,1.66,48)
    g.tube("iron",(0,0,1.3),(0,0,1.76),1.59,n=48)
    for s in (-1,1):
        for j in (-1,1):
            g.tube("steel",(1.21*s,1.15*j,1.49),(1.3*s,0,4.23),.2)
        g.tube("white",(1.2*s,-.44,4.12),(1.2*s,.44,4.12),.376,n=24)
    g.tube("steel",(0,0,1.48),(0,0,4.56),.41,n=28)
    dish(g,(0,0,4.51),4.91,(0,-.57,.81))
    g.export("radio_telescope",.015)
    g=Mesh()
    g.tube("steel",(0,.13,.53),(0,-.01,.53),.084)
    dish(g,(0,0,.46),.473,(-.35,-.85,.41))
    g.export("satellite_dish")
    g=Mesh()
    for i in range(3):
        t=tau*i/3
        tip=(.29*cos(t),.29*sin(t),.014)
        g.tube("iron",tip,(0,0,1.01),.023,.033)
        g.tube("chrome",(.17*cos(t),.17*sin(t),.43),(0,0,.48),.013)
    g.tube("steel",(0,0,.48),(0,0,1.119),.039)
    g.tube("ink",(0,-.28,.949),(0,.427,1.477),.081,n=26)
    g.tube("chrome",(0,-.338,.905),(0,-.21,1.),.062)
    g.tube("ebony",(0,.351,1.415),(0,.441,1.489),.102,n=32)
    g.tube("blue",(0,.438,1.484),(0,.449,1.491),.083,n=32)
    g.export("telescope")


def astronomy():
    g=Mesh()
    g.lathe('wood',(0,0,0),[(0,.52),(.062,.52),(.093,.43),(.186,.42),(.24,.315),(.39,.12)])
    for i in range(4):
        a=i*tau/4
        x,y=cos(a),sin(a)
        g.tube("brass",(.33*x,.33*y,.19),(.66*x,.66*y,1.21),.043)
    c=Vector((0,0,1.21))
    for i,a in enumerate(((1,0,0),(0,1,0),(0,0,1),(1,.6,.57),(.125,.41,.93),(-.8,.3,.56))):
        r=.707-.043*i
        g.ring("brass",c,r,.027,a,84)
        if i==2:
            for j in range(72):
                v=Vector((cos(tau*j/72),sin(tau*j/72),0))
                g.tube("wood",c+v*(r-.01),c+v*(r+.047 if j%9 else r+.077),.005,n=6)
    g.tube("brass",(0,-.315,.485),(0,.315,1.935),.024)
    g.oval("teal",c,(.178,.178,.178),0,32)
    g.export("armillary_sphere",.002)
    g=Mesh()
    g.lathe("stone",(0,0,0),[(0,.3),(.144,.3),(.203,.212),(.263,.187),(2.87,.112),(2.971,.073)],8)
    for i in range(15):
        z=.33+i*.169
        g.tube("brass",(0,-.13,z),(0,-.197,z),.016)
    g.tube("brass",(-.244,0,2.98),(.244,0,2.98),.031)
    g.export("gnomon_pillar")
    g=Mesh()
    g.lathe("brick",(0,0,0),[(0,.83),(.42,.83),(.54,.723),(7.99,.489)],60)
    for i in range(8):
        z=i+.41
        g.ring("iron",(0,0,z),.734-.031*z,.041)
    for i in range(22):
        z=.54+i*.31
        g.tube("iron",(-.149,-.746+.032*z,z),(.149,-.746+.032*z,z),.015,n=8)
    g.tube("iron",(0,0,8),(0,0,8.02),.405,n=36)
    g.export("smokestack")
    g=Mesh()
    for i in (-2,0,2):
        solar(g,i,0,.07,1.99,3.12,8,12)
        g.tube("steel",(i,0,-.5),(i,0,.06),.086)
        g.tube("steel",(i,-1.39,.03),(i,1.39,.03),.065)
    g.export("solar_array")


def controlled():
    g=Mesh()
    g.box("stone",(0,0,.075),(10.21,6.21,.15))
    g.box("sea",(0,0,.585),(10,6,.05))
    for s in (-1,1):
        g.box("glass",(s*5,0,1.16),(.073,6.06,2.13))
        g.box("glass",(0,s*3,1.16),(10,.073,2.13))
        g.box("steel",(0,s*3,2.19),(10.25,.2,.18))
        g.box("steel",(s*5,0,2.19),(.2,6.23,.18))
        for i in range(-5,6,2):
            g.box("chrome",(i,s*3,1.1),(.094,.184,2.2))
        for i in range(-1,2,2):
            g.box("chrome",(s*5,i,1.1),(.18,.1,2.2))
    for x in (-4.2,-3.6):
        g.tube("chrome",(x,-3.3,0),(x,-3.3,2.6),.042)
        g.tube("chrome",(x,-3.3,2.6),(x,-2.68,2.6),.042)
        g.tube("chrome",(x,-2.68,2.6),(x,-2.68,.61),.042)
    for i in range(8):
        g.tube("chrome",(-4.2,-3.3,.29*i+.13),(-3.6,-3.3,.29*i+.13),.042)
    g.export("training_tank",.009)
    g=Mesh()
    g.ring("iron",(0,0,.12),4.53,.123,n=112)
    g.tube("steel",(2.53,0,0),(2.53,0,2.2),.61,n=48)
    g.box("white",(1.549,0,2.06),(3.1,.72,.37))
    g.box("iron",(0,0,.911),(1.68,1.73,.178))
    for side in (-1,1):
        g.ring("chrome",(side*.835,0,1.693),.914,.09,(1,0,0))
        g.tube("white",(side*.883,0,1.69),(side*1.18,0,1.69),.285,n=36)
        g.tube("white",(side*.99,0,1.69),(side*.99,0,2.87),.124)
    g.tube("white",(-1,0,2.87),(1,0,2.87),.124)
    g.box("white",(0,.849,1.719),(1.68,.174,1.565))
    for angle in (pi,pi*.5,pi*1.5):
        g.tube("steel",(2.53,0,.47),(2.53+1.245*cos(angle),1.245*sin(angle),0),.151)
    g.export("centrifuge",.018)


def hatch():
    for name,r in (("spacecraft_hatch",.52),("porthole",.291)):
        g=Mesh()
        g.tube("steel",(0,0,r),(0,-.059,r),r,n=64)
        g.tube("ink",(0,-.061,r),(0,-.072,r),r*.811,n=64)
        g.ring("chrome",(0,-.055,r),r*.85,.04,(0,1,0))
        for i in range(20):
            x,z=r*.94*cos(tau*i/20),r+r*.94*sin(tau*i/20)
            g.tube("iron",(x,-.059,z),(x,-.077,z),.012,n=6)
        if name=="spacecraft_hatch":
            g.ring("red",(0,-.133,r),.239,.017,(0,1,0))
            g.tube("steel",(0,-.074,r),(0,-.157,r),.062)
            for i in range(4):
                g.tube("chrome",(0,-.131,r),(.24*cos(i*pi/2),-.131,r+.24*sin(i*pi/2)),.012)
        g.export(name,.002)
    g=Mesh()
    g.box("amber",(0,0,.049),(.175,.179,.095))
    g.tube("iron",(0,0,.096),(0,0,.136),.067,n=24)
    g.lathe("red",(0,0,.132),[(0,.034),(.019,.034),(.038,.064),(.067,.064),(.074,.056)])
    g.export("emergency_stop")
    g=Mesh()
    g.tube("steel",(-.38,0,.037),(.35,0,.037),.019)
    g.tube("rubber",(-.38,0,.037),(-.193,0,.037),.031)
    g.tube("steel",(.35,0,.037),(.427,0,.094),.025)
    g.export("hatch_tool")
    g=Mesh()
    g.lathe("steel",(0,0,0),[(0,.226),(.101,.226),(.147,.119),(.227,.093),(4,.042)])
    g.oval("brass",(0,0,4.017),(.073,.073,.073))
    g.export("flag_pole")


def laboratory():
    for name,r,h,m in (("biosphere_canister",.394,.9,"glass"),("sample_canister",.24,.582,"chrome")):
        g=Mesh()
        g.tube(m,(0,0,.071),(0,0,h-.061),r*.914,n=56)
        g.tube("steel",(0,0,0),(0,0,.081),r,n=56)
        g.tube("steel",(0,0,h-.063),(0,0,h),r,n=56)
        for z in (.086,h-.07):
            g.ring("iron",(0,0,z),r*.923,.015)
        for i in range(12):
            x,y=r*.921*cos(tau*i/12),r*.921*sin(tau*i/12)
            g.tube("brass",(x,y,h),(x,y,h+.012),.013,n=6)
            if i%3==0:
                g.tube("steel",(x,y,.069),(x,y,h),.013)
        g.box("ebony",(0,-r*.919,h-.053),(.113,.036,.066))
        g.box("screen",(0,-r*.919-.021,h-.053),(.082,.009,.033))
        g.export(name)
    g=Mesh()
    for s in (-1,1):
        g.tube("green",(0,0,0),(.02*s,-.02*s,.183),.009,.004,n=8)
        for i in range(4):
            z=.09+.035*i
            g.oval("leaf",(.041*s,.018*i-.032,z),(.074,.034,.016),.04,12)
    g.export("plant_sprout",.001)
    g=Mesh()
    g.box("steel",(0,0,.23),(.793,.592,.447))
    for x in (-.354,.354):
        for y in (-.27,.27):
            g.box("iron",(x,y,.241),(.086,.074,.482))
    for x in (-.231,.231):
        g.box("chrome",(x,-.302,.325),(.068,.034,.107))
    g.box("ink",(0,-.3,.177),(.385,.029,.143))
    g.box("screen",(-.073,-.322,.176),(.185,.013,.081))
    for i in range(3):
        g.tube("red" if not i else "brass",(.058+.042*i,-.318,.182),(.058+.042*i,-.35,.182),.013)
    g.ring("steel",(0,0,.458),.143,.014)
    g.export("instrument_box")


def moon():
    g=Mesh()
    g.oval("lunar",(0,0,3),(3,.217,3),0,88)
    for i in range(89):
        t=RNG.uniform(0,tau)
        r=RNG.uniform(.1,2.735)
        d=RNG.uniform(.022,.286)
        g.oval("stone",(r*cos(t),-.217*math.sqrt(1-(r/3)**2),3+r*sin(t)),(d,.033,d),.069,12)
    g.export("moon_disc",0)
    g=Mesh()
    g.oval("sea",(0,0,9),(9,9,9),0,92)
    for i in range(75):
        t=RNG.uniform(0,6.283)
        s=RNG.uniform(-1.13,1.23)
        n=Vector((cos(t)*cos(s),sin(t)*cos(s),sin(s)))
        c=Vector((0,0,9))+n*8.931
        if i%4:
            g.oval("white",c,(RNG.uniform(.9,1.79),.17,.142),.29,12)
    g.export("earth_globe",0)
    g=Mesh()
    g.oval("teal",(0,0,.132),(.103,.138,.129),0,28)
    g.oval("teal",(0,-.088,.238),(.093,.081,.083),0,26)
    for sx in (-1,1):
        g.oval("teal",(.041*sx,-.061,.332),(.026,.023,.082))
        g.oval("ebony",(.051*sx,-.155,.241),(.012,.012,.012))
        g.oval("teal",(.075*sx,-.042,.038),(.051,.093,.028))
    g.oval("teal",(0,.117,.121),(.05,.05,.05))
    g.export("jade_rabbit",0)


spacecraft()
stations()
optics()
astronomy()
controlled()
hatch()
laboratory()
moon()
