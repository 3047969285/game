"""Exhibition, studio and theatre props. Run in Blender 4.5."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from set_meshes import Mesh, Vector, sin, cos, pi, tau, bpy


def lettering(g,text,at,width,mat="brass",height=None):
    """Outline Blender's bundled font; no external font payloads."""
    curve=bpy.data.curves.new('sign','FONT')
    curve.body=text
    curve.align_x='CENTER'
    curve.align_y='CENTER'
    curve.resolution_u=4
    curve.extrude=.008
    obj=bpy.data.objects.new('type',curve)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    scale=min(width/obj.dimensions.x,(height or width)/obj.dimensions.y)
    dep=bpy.context.evaluated_depsgraph_get()
    mesh=obj.evaluated_get(dep).to_mesh()
    start=len(g.xyz)
    x,y,z=at
    g.xyz.extend((x+v.co.x*scale,y-v.co.z*scale,z+v.co.y*scale) for v in mesh.vertices)
    for f in mesh.polygons:
        g.faces.append(tuple(start+i for i in f.vertices))
        g.slots.append(g.mats.setdefault(mat,len(g.mats)))
    obj.evaluated_get(dep).to_mesh_clear()
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.curves.remove(curve)


def panels():
    panels={
        "unicef_banner":(1.2,.8,"blue","white","UNICEF","FOR EVERY CHILD"),
        "film_poster":(1.2,1.8,"ink","linen","AUDREY","HEPBURN"),
        "occupation_banner":(1,1.4,"wine","linen","1944","THE NETHERLANDS"),
        "quote_wall":(6,2.4,"wood","brass","For beautiful eyes, look for the good in others","AUDREY HEPBURN"),
        "troupe_banner":(3,2,"wine","brass","PEKING OPERA","MEI LANFANG"),
        "name_placard":(.6,.3,"ebony","brass","MEI LANFANG","BACKSTAGE"),
        "opera_poster":(2,2.4,"wine","linen","PEKING OPERA","1927"),
        "mission_board":(2.4,1.6,"ink","white","CHANG'E","LUNAR EXPLORATION"),
        "instrument_sa":(.9,.6,"green","white","SAUDI ARABIA","INSTRUMENT"),
        "poem_scroll":(.6,1.4,"linen","ink","THE MOON","LI BAI"),
    }
    for name,(w,h,base,mat,title,sub) in panels.items():
        g=Mesh()
        g.box(base,(0,0,h/2),(w,.024,h))
        for x in (-w*.475,w*.475):
            g.box(mat,(x,-.014,h/2),(.003*w,.003,.91*h))
        for z in (.047*h,.953*h):
            g.box(mat,(0,-.014,z),(.95*w,.003,.003*h))
        lettering(g,title,(0,-.019,h*.62),w*.794,mat,h*.22)
        lettering(g,sub,(0,-.019,h*.377),w*.53,mat,h*.091)
        if name in ('poem_scroll','troupe_banner','opera_poster'):
            for z in (.021,h-.021):
                g.tube("wood",(-.548*w,0,z),(.548*w,0,z),.027,n=20)
        if name=='mission_board':
            g.tube("steel",(-.86,-.024,.323),(.86,-.024,.323),.009)
            for i,year in enumerate(('2007','2010','2013','2019','2020')):
                x=-.833+.415*i
                g.tube("glow",(x,-.024,.323),(x,-.041,.323),.031)
                lettering(g,year,(x,-.019,.193),.158)
        if name=='poem_scroll':
            g.tube('brass',(0,-.018,1.102),(0,-.021,1.102),.127,n=56)
        g.export(name,0)


def curtains():
    for name,width,mat in (('stage_curtain',8,'wine'),('set_backdrop',6,'teal')):
        g=Mesh()
        rows=[]
        for j in range(13):
            front=[]
            for i in range(245):
                x=width*(i/244-.5)
                y=.119*cos(tau*i/12.2)+.034*sin(tau*i/6.1+.216*j)
                z=j/3+.053*(1-j/12)*cos(tau*i/24.4)
                front.append((x,y,z))
            rows.append(front+[(x,y+.012,z) for x,y,z in reversed(front)])
        g.patch(rows,mat,smooth=True)
        g.tube("brass",(-width*.51,0,4),(width*.51,0,4),.049)
        for i in range(20):
            g.ring("brass",((i-9.5)*width/20,0,3.973),.063,.013,(1,0,0),22)
        g.export(name,0)
    g=Mesh()
    g.tube("oak",(-3,0,1.089),(3,0,1.089),.029,n=24)
    g.tube("oak",(-3,0,.751),(3,0,.751),.026,n=24)
    for i in (-2.51,0,2.51):
        g.tube("iron",(i,0,0),(i,0,1.066),.024)
        g.tube("steel",(i,0,0),(i,0,.032),.122,n=26)
        for z in (1.089,.751):
            g.ring("chrome",(i,0,z),.033,.01,(1,0,0))
    g.export("ballet_barre",.001)


def studio():
    g=Mesh()
    g.box("wood",(0,0,.398),(.634,.057,.791))
    g.box("chrome",(0,-.036,.41),(.566,.021,.693))
    for side in (-1,1):
        g.box("brass",(side*.292,-.043,.41),(.019,.017,.729))
        for i in range(5):
            g.oval("glow",(side*.316,-.057,.15+i*.127),(.024,.024,.024))
    g.box("wood",(0,0,.023),(.59,.235,.046))
    g.export("makeup_mirror",.002)
    g=Mesh()
    g.box("wood",(0,0,.083),(3,.084,.161))
    for i in range(14):
        x=(i-6.5)*.207
        g.tube("brass",(x,0,.083),(x,-.075,.083),.049)
        g.oval("glow",(x,-.105,.083),(.061,.063,.061))
    g.export("vanity_bulbs")
    g=Mesh()
    g.box("wood",(0,0,.411),(1.76,.211,.822))
    for x in (-.814,.814):
        for y in (-.335,.335):
            g.tube("wood",(x,y,0),(x,y,1.549),.047)
            g.tube("oak",(x,y,.324),(x,-y,1.31),.035)
        g.tube("oak",(x,-.344,1.508),(x,.344,1.508),.036)
    for z,y in ((1.451,.26),(.674,-.251)):
        g.tube("wood",(-.841,y,z),(.841,y,z),.078)
    for i in range(52):
        x=(i-25.5)*.023
        g.tube("linen" if i%4 else "red",(x,.26,1.478),(x,-.251,.699),.006,n=6)
    g.export("weaving_loom",.005)


def tripod(g,z):
    g.tube("iron",(0,0,z*.47),(0,0,z),.026)
    for i in range(3):
        t=tau*i/3
        v=Vector((cos(t),sin(t),0))
        g.tube("iron",v*.38,(0,0,z*.685),.024)
        g.tube("chrome",v*.31+Vector((0,0,z*.126)),(0,0,z*.68),.028)
        g.tube("steel",v*.24+Vector((0,0,z*.25)),(0,0,z*.28),.009)


def light(g,x,z):
    g.tube("iron",(x,-.19,z),(x,.19,z),.188,n=36)
    g.tube("brass",(x,-.21,z),(x,-.17,z),.194,n=36)
    g.tube("glow",(x,-.217,z),(x,-.201,z),.155,n=36)
    for side in (-1,1):
        g.box("iron",(x+side*.161,-.287,z),(.012,.176,.273),side*.39)
        g.box("ebony",(x,-.27,z+side*.163),(.313,.136,.021))
    for i in range(7):
        g.ring("steel",(x,-.105+i*.037,z),.187,.006,(0,1,0),32)


def cinema():
    g=Mesh()
    tripod(g,1.013)
    g.box("ebony",(0,0,1.143),(.298,.41,.261))
    for y in (-.122,.122):
        g.tube("iron",(-.12,y,1.358),(.12,y,1.358),.131,n=40)
        for side in (-1,1):
            g.ring("chrome",(side*.119,y,1.358),.118,.009,(1,0,0))
            for j in range(5):
                a=tau*j/5
                c=Vector((side*.114,y+.069*cos(a),1.358+.069*sin(a)))
                g.tube("ebony",c,c+Vector((side*.011,0,0)),.026)
    g.tube("iron",(0,.194,1.154),(0,.42,1.154),.081,.126,36)
    for i in range(7):
        g.ring("steel",(0,.246+i*.025,1.154),.093+i*.005,.005,(0,1,0))
    g.tube("blue",(0,.42,1.154),(0,.424,1.154),.093,n=36)
    g.tube("chrome",(-.15,0,1.081),(-.191,-.43,.991),.017)
    g.export("film_camera")
    g=Mesh()
    tripod(g,1.795)
    light(g,0,1.814)
    g.export("studio_light")
    g=Mesh()
    for y in (-.149,.149):
        g.tube("steel",(-4,y,.465),(4,y,.465),.036)
        g.tube("steel",(-4,y,.135),(4,y,.135),.036)
        for i in range(20):
            a,b=(-4+.4*i,-3.6+.4*i)
            g.tube("steel",(a,y,.465),(b,y,.135),.023,n=8)
            g.tube("steel",(b,y,.465),(a,y,.135),.023,n=8)
    for x in (-3,-1,1,3):
        light(g,x,-.039)
        g.tube("iron",(x,0,0),(x,0,.47),.044)
    g.export("spotlight_rig")


def podium():
    for name,w,h in (("stage_podium",1.2,1.1),("podium",.8,1.2)):
        g=Mesh()
        g.box("wood",(0,0,h/2),(w*.806,.417,h-.075))
        g.box("oak",(0,0,.036),(w,.523,.072))
        for z in (.093,h-.076):
            g.box("brass",(0,0,z),(w*.864,.471,.029))
        g.box("wood",(0,0,h-.034),(w,.574,.068))
        for i in range(15):
            g.box("oak",((i-7)*w*.046,-.214,h*.5),(w*.031,.026,h*.765))
        g.export(name)
    g=Mesh()
    g.lathe("ebony",(0,0,0),[(0,.157),(.05,.157),(.076,.119),(.143,.119),(.158,.099)])
    g.lathe("brass",(0,0,0),[(.158,.091),(.193,.059),(.36,.036),(.51,.067),(.582,.046),(.739,.096),(.798,.036)])
    g.oval("brass",(0,-.01,.842),(.057,.059,.071))
    for x in (-.08,.08):
        g.tube("brass",(x,0,.742),(x,-.052,.62),.025)
        g.tube("brass",(x,-.052,.62),(-x*.5,-.066,.72),.021)
    g.export("award_statue",.001)
    g=Mesh()
    g.box("wood",(0,0,.23),(.57,.395,.46))
    for side in (-1,1):
        g.box("oak",(0,side*.107,.476),(.61,.19,.039))
        g.box("brass",(side*.236,0,.477),(.141,.404,.041))
    g.box("ebony",(0,0,.469),(.306,.034,.011))
    lettering(g,"1927",(0,-.202,.253),.295)
    g.export("ballot_box",.001)


def wardrobe():
    g=Mesh()
    for side in (-1,1):
        g.tube("brass",(side*.792,0,.043),(side*.792,0,1.781),.021)
        g.tube("brass",(side*.792,-.296,.061),(side*.792,.296,.061),.026)
    g.tube("brass",(-.842,0,1.765),(.842,0,1.765),.026)
    for j in range(7):
        x=(j-3)*.195
        g.ring("brass",(x,0,1.748),.044,.006,(1,0,0))
        for s in (-1,1):
            g.tube("oak",(x,0,1.71),(x,s*.236,1.577),.016)
        rows=[]
        for z,w in ((.27,.31),(1,.227),(1.57,.286),(1.676,.091)):
            rows.append([(x+.072*cos(tau*i/32)+.014*sin(tau*i/4),w*sin(tau*i/32),z) for i in range(32)])
        g.patch(rows,("teal","wine","linen","blue")[j%4],smooth=True)
        g.ring("brass",(x,0,1.644),.087,.009)
    g.export("costume_rack")
    g=Mesh()
    for k in (-1,1):
        for y in (-.238,.238):
            g.tube("wood",(.374*k,y,0),(.29*k,y,.591),.033)
    g.lathe("red",(0,0,.502),[(0,.35),(.117,.416),(.26,.424),(.39,.345)])
    for z in (.524,.871):
        g.ring("brass",(0,0,z),.36,.019)
        for i in range(24):
            t=tau*i/24
            g.oval("brass",(.37*cos(t),.37*sin(t),z),(.015,.015,.015),0,8)
    g.tube("linen",(0,0,.885),(0,0,.899),.35,n=36)
    for side in (-1,1):
        g.tube("oak",(-.281,.1*side,.923),(.272,.023*side,.923),.012)
    g.export("drum_set",.002)


def relief():
    g=Mesh()
    for i in range(6):
        for j in range(14):
            a=tau*(j+i*.5)/14
            g.box("stone",(.601*cos(a),.601*sin(a),.095+.181*i),(.256,.211,.175),a+pi/2)
    for x in (-.613,.613):
        g.tube("wood",(x,0,.96),(x,0,1.69),.059,n=10)
    g.tube("wood",(-.746,0,1.567),(.746,0,1.567),.086)
    g.tube("rope",(0,0,0),(0,0,1.561),.012)
    g.export("dry_well")
    g=Mesh()
    g.oval("linen",(0,0,.18),(.255,.196,.189),.057,28)
    for x in (-.089,.089):
        for i in range(32):
            a,b=tau*i/32,tau*(i+1)/32
            g.tube("rope",(x,.192*cos(a),.179+.181*sin(a)),(x,.192*cos(b),.179+.181*sin(b)),.011,n=8)
    g.tube("leather",(-.126,0,.368),(.126,0,.368),.019)
    g.export("refugee_bundle",.001)
    g=Mesh()
    g.box("iron",(0,0,.562),(4.835,1.859,.277))
    g.box("white",(-1.749,0,1.349),(1.359,2.013,1.498))
    g.box("linen",(.778,0,1.628),(3.418,2.075,1.715))
    g.box("ink",(-2.442,0,1.693),(.038,1.871,.585))
    for s in (-1,1):
        g.box("ink",(-1.784,s*1.023,1.693),(1.047,.039,.585))
        g.box("steel",(-1.437,s*1.041,1.204),(.251,.038,.049))
        g.box("blue",(.778,s*1.046,1.256),(3.411,.041,.368))
        for i in range(6):
            g.box("steel",(-.82+i*.634,s*1.061,1.628),(.05,.038,1.69))
        for x in (-1.584,.954,1.831):
            g.tube("rubber",(x,.721*s,.398),(x,1.095*s,.398),.397,n=36)
            g.tube("steel",(x,1.091*s,.398),(x,1.117*s,.398),.231,n=32)
            g.tube("iron",(x,1.107*s,.398),(x,1.138*s,.398),.099,n=24)
            for j in range(8):
                a=tau*j/8
                g.oval("chrome",(x+.141*cos(a),1.119*s,.398+.141*sin(a)),(.021,.017,.02),0,8)
    lettering(g,"RELIEF",(.746,-1.081,1.847),1.351,"blue")
    g.export("relief_truck",.004)


def exhibition():
    g=Mesh()
    g.box("plaster",(0,2.921,2.087),(10,.192,4.174))
    for x in (-4.92,4.92):
        g.box("stone",(x,0,2.056),(.18,5.784,4.112))
        for y in (-2.62,0,2.62):
            g.tube("plaster",(x*.925,y,0),(x*.925,y,4.09),.221,n=32)
            g.tube("brass",(x*.925,y,.089),(x*.925,y,.161),.255,n=32)
    g.box("wood",(0,0,4.142),(10,6,.149))
    for i in range(-4,5):
        g.box("glow",(i,0,4.056),(.072,5.641,.028))
    g.export("museum_hall",.012)
    g=Mesh()
    g.tube("wood",(0,0,0),(0,0,2.148),.078,.026)
    for j in range(24):
        z=.36+j*.073
        r=.684-.023*j
        for i in range(18):
            a=tau*i/18+j*.96
            x,y=r*cos(a),r*sin(a)
            g.tube("green",(0,0,z+.183),(x,y,z),r*.176,.008,7)
            if i%5==0 and j%2==0:
                g.oval("red" if i%2 else "brass",(x*.81,y*.81,z+.009),(.041,.041,.041),0,9)
    g.oval("brass",(0,0,2.17),(.08,.08,.08))
    g.export("christmas_tree",0)


panels()
curtains()
studio()
cinema()
podium()
wardrobe()
relief()
exhibition()
