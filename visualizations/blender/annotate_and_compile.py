"""Publication artwork and time-based typography. Uses only system Pycairo and FFmpeg."""
import argparse,json,math,subprocess
from pathlib import Path
import cairo

ROOT=Path(__file__).resolve().parent
R=ROOT/'renders'
ledger=json.loads((ROOT/'cache/summary_data.json').read_bytes())
M=ledger['results']
tables=ledger['tables']
timeline=tables['timeline']
G,H=M['g6'],M['g61']
DARK='07121d'
INK='050e16'
WHITE='f2f6f8'
GRAY='b0c4d1'
FAINT='7895a7'
CYAN='65eee2'
GOLD='f9b77d'
RED='ff8669'
STEEL='b7c7d6'
MINT='4ccbbd'
FONT='Lato'
MONO='DejaVu Sans Mono'
SCOPE1='Magnet assembly mass only. Zero auxiliary mass. Excludes the cryostat, refrigeration, shielding, leads, quench protection and power conversion.'
SCOPE2='Stored magnetic energy is measured in MWh. Converter rating and ramp rate set discharge power in MW.'
gallery=['04','10','14','07','13','08','06','g6']
family=['Compact solenoid','Active shield','Mirrored stack','Helical torus','Discrete toroid','Fourier curve','Contour toroid','480 stations']
detail=['NbTi  ·  aramid  ·  titanium','REBCO  ·  0.069 mT at 3 m','NbTi  ·  four coils','NbTi  ·  χ = 0.0014','NbTi  ·  bucking vault','Nb₃Sn  ·  9.87 T','NbTi  ·  14.96 MWh','Nb₃Sn  ·  36.68 MWh']
stages=['REBCO','NbTi','Low fill','Matched','6 turns','10 turns','480','512']

# One-based cut points. Only the closing card changes speed. The chart and
# camera retain their original timing under the dissolve.
SOURCE_FRAMES=528
CARD_START=487
CARD_FADE=7*3
CARD_FULL=CARD_START+CARD_FADE
FILM_FRAMES=CARD_START-1+3*(SOURCE_FRAMES-CARD_START+1)

def rgb(h): return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
def load(path): return cairo.ImageSurface.create_from_png(str(path))
def source(i,preview=False): return next((R/('preview' if preview else 'raw')).glob(f'{i:02}_*.png'))

class Art:
    def __init__(self,width=2560):
        self.s=cairo.ImageSurface(cairo.FORMAT_RGB24,width,width*9//16)
        self.c=cairo.Context(self.s)
        self.c.scale(width/1920,width/1920)
        self.rect(0,0,1920,1080,INK)
    def save(self,path): self.s.write_to_png(str(path))
    def rect(self,x,y,w,h,color=DARK,alpha=1):
        c=self.c
        c.set_source_rgba(*rgb(color),alpha)
        c.rectangle(x,y,w,h)
        c.fill()
    def line(self,points,color=FAINT,width=1,alpha=1):
        c=self.c
        c.set_line_width(width)
        c.set_source_rgba(*rgb(color),alpha)
        for i,p in enumerate(points): (c.line_to if i else c.move_to)(*p)
        c.stroke()
    def dot(self,x,y,r=4,color=CYAN):
        c=self.c
        c.arc(x,y,r,0,2*math.pi)
        c.set_source_rgb(*rgb(color))
        c.fill()
    def label(self,x,y,text,size=22,color=WHITE,bold=False,align='left',mono=False,limit=None,alpha=1):
        c=self.c
        c.select_font_face(MONO if mono else FONT,cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        w=c.text_extents(text).x_advance
        if limit and w>limit:
            c.set_font_size(size*limit/w)
            w=c.text_extents(text).x_advance
        left=x-w*{'left':0,'center':.5,'right':1}[align]
        assert left>=-1 and left+w<1921,(text,left,w)
        c.move_to(left,y)
        c.set_source_rgba(*rgb(color),alpha)
        c.show_text(text)
        return w
    def picture(self,im,x=0,y=0,w=1920,h=1080,alpha=1,crop=False):
        if isinstance(im,Path): im=load(im)
        c=self.c
        c.save()
        c.rectangle(x,y,w,h)
        c.clip()
        factor=(max if crop else min)(w/im.get_width(),h/im.get_height())
        c.translate(x+(w-im.get_width()*factor)/2,y+(h-im.get_height()*factor)/2)
        c.scale(factor,factor)
        c.set_source_surface(im,0,0)
        c.get_source().set_filter(cairo.FILTER_BEST if w<1600 else cairo.FILTER_GOOD)
        c.paint_with_alpha(alpha)
        c.restore()
    def shade(self,x,y,w,h,a,b,horiz=False,color=INK):
        c=self.c
        gr=cairo.LinearGradient(x,y,x+w if horiz else x,y if horiz else y+h)
        gr.add_color_stop_rgba(0,*rgb(color),a)
        gr.add_color_stop_rgba(1,*rgb(color),b)
        c.set_source(gr)
        c.rectangle(x,y,w,h)
        c.fill()
    def leader(self,points,text,color=CYAN,align='left',width=240):
        self.line(points,color,1.5,.92)
        self.dot(*points[0],4.8,color)
        x,y=points[-1]
        self.label(x,y-10,text,20,WHITE,True,align,limit=width)
    def scale(self,x,y,w,txt):
        self.line([(x,y-5),(x,y+4),(x,y),(x+w,y),(x+w,y+4),(x+w,y-5)],WHITE,2)
        self.label(x+w+12,y+5,txt,16,GRAY,mono=True)
    def header(self,n,title,sub=None):
        self.rect(62,43,37,5,CYAN)
        self.label(114,53,f'FLUXLAB    /    SMES     +     {n:02}   —   06',17,CYAN,mono=True)
        self.label(60,123,title,55,WHITE,True,limit=1610)
        if sub: self.label(63,164,sub,23,GRAY,limit=1755)
    def footer(self,n):
        self.rect(0,990,1920,90,INK)
        self.line([(62,990),(1858,990)],FAINT,1,.6)
        self.label(62,1025,SCOPE1,18,GRAY)
        self.label(62,1054,SCOPE2,18,GRAY)
        self.label(1858,1044,f'FL  /  {n:02}',19,CYAN,align='right',mono=True)

def score(k):
    return format(M[k]['wh_kg'],'.3f' if k=='13' else '.4f' if k=='07' else '.2f')

def single(a,n,img):
    a.picture(img,275,34,1635,920)
    a.shade(274,0,427,990,1,0,True)
    a.shade(0,33,1920,162,.85,0)
    a.shade(0,877,1920,78,0,1)
    a.header(n,'The 480-station toroid' if n==1 else 'Inside a winding pack')
    if n==1:
        a.label(62,180,'Nb₃Sn    /    4.2 K    /    Level 10',21,GRAY,True)
        a.label(57,323,score('g6'),106,CYAN,True)
        a.label(349,320,'Wh/kg',28,CYAN,True)
        a.label(62,361,'Specific energy',23,WHITE,True)
        stats=[('Stored magnetic energy',f"{G['energy_kwh']/1000:.2f} MWh"),('Magnet assembly mass',f"{G['mass_kg']/1000:,.1f} t"),('Peak winding field',f"{G['peak_t']:.2f} T"),('Bearing stress',f"{G['bearing']:.1f} MPa"),('Current margin',f"{G['current_margin']:.1%}")]
        for i,(name,value) in enumerate(stats):
            y=436+i*91
            a.label(62,y,name,20,GRAY)
            a.label(62,y+37,value,31,WHITE,True)
        a.leader([(937,231),(842,220),(602,220)],'Biot–Savart field lines')
        a.leader([(1346,381),(1440,202),(1793,202)],'Carbon ties and titanium struts',GOLD,'right',335)
        a.leader([(951,823),(1045,894),(1300,894)],'1.80 m scale figure',CYAN,'right')
        a.scale(64,913,147.4,'5 m at centre')
        a.label(1856,959,'Ø 39.84 m    /    3 bundles    /    10 poloidal turns',22,GRAY,True,'right')
    else:
        a.label(62,179,'60° inspection window    /    480 stations',21,GRAY,True)
        for i,(headline,sub) in enumerate([('1.38 × 0.68 m','Pack build × height'),('21.8%','Conductor fill by volume'),('723.8 t','Nb₃Sn composite'),('458.2 t','Winding matrix')]):
            a.label(62,302+i*120,headline,40,CYAN if i==0 else WHITE,True)
            a.label(62,338+i*120,sub,21,GRAY)
        a.leader([(782,615),(628,793),(405,793)],'Bronze-route cable',GOLD)
        a.leader([(1198,305),(1100,134),(906,134)],'Carbon beam casing',CYAN)
        a.leader([(1510,360),(1645,255),(1852,255)],'Titanium saddle',GOLD,'right')
        a.leader([(1301,584),(1600,544),(1850,544)],'Epoxy matrix',CYAN,'right')
        a.leader([(1525,740),(1678,817),(1850,817)],'Strut',GOLD,'right')
        a.scale(64,862,98,'0.25 m at centre')
        a.label(62,948,'Illustrative cable grouping, casing and joints. The solver represents the pack as a uniform composite. Masses cover all three bundles.',21,GRAY)

def twins(a,n,img):
    a.picture(img)
    a.shade(0,0,1920,260,1,0)
    a.shade(0,708,1920,132,0,1)
    a.rect(0,840,1920,156,INK)
    a.line([(960,174),(960,952)],FAINT,1,.55)
    if n==3:
        a.header(n,'What carries the magnetic load?')
        a.label(64,194,'02   /   Bonded NbTi solenoid',29,WHITE,True)
        a.label(64,230,'10.47 Wh/kg at level 7     ·     fails at levels 8–10',22,RED,True)
        a.label(1010,194,'480   /   Decoupled Nb₃Sn toroid',29,WHITE,True)
        a.label(1010,230,'17.73 Wh/kg at level 10     ·     C/E = 0.361',22,CYAN,True)
        a.leader([(736,633),(611,679),(330,679)],'42.6 cm carbon former',GOLD)
        a.scale(64,776,193,'5 m')
        a.scale(1010,776,196,'10 m')
        for j,(title,l1,l2,l3) in enumerate([
            ('664 MN inward at level 10','Two radial cells reveal inward loading hidden by a single cell.',
             'External-pressure buckling reaches 110.5× the limit.','The winding also exceeds its modeled critical current.'),
            ('T − C = 139.6 GN·m','Carbon ties carry tension. Titanium struts carry compression.',
             'Per unit of force × span, titanium needs 6.7× the mass',
             'of the strain-limited carbon ties before buckling.')]):
            x=64+946*j
            a.label(x,837,title,31,CYAN if j else RED,True)
            for i,txt in enumerate((l1,l2,l3)): a.label(x,878+33*i,txt,23,GRAY)
        a.dot(1790,777,7,RED)
        a.label(1770,783,'Compression',19,WHITE,True,'right')
        a.dot(1595,777,7,CYAN)
        a.label(1576,783,'Tension',19,WHITE,True,'right')
    else:
        a.header(n,'Two finalists at 36.68 MWh')
        for j,(key,count) in enumerate((('g6',480),('g61',512))):
            r=M[key]
            x=64+946*j
            a.label(x,192,f'{count} stations    /    {3+j} bundles',28,WHITE,True)
            a.label(x,232,f"{r['wh_kg']:.2f} Wh/kg    ·    {r['mass_kg']/1000:,.1f} t    ·    {r['peak_t']:.2f} T peak",24,CYAN,True)
            a.scale(x,780,196,'10 m')
            a.label(x,839,f"{r['bearing']:.1f} MPa bearing stress",30,CYAN if j else WHITE,True)
            a.label(x+814,838,f"{r['screen']:.1f} MPa max screen",21,GRAY,True,'right')
            a.label(x,885,f"{r['mass']['conductor']/1000:.0f} t Nb₃Sn     /     {r['mass']['supports']/1000:.0f} t Ti struts     /     {r['current_margin']:.1%} current margin",23,WHITE)
            row=next(q for q in tables['support'] if q['design']==key and q['level']=='7' and q['source']=='full')
            a.label(x,935,f"Level 7    {float(row['wh_kg']):.2f} Wh/kg      →      Level 10    {r['wh_kg']:.2f} Wh/kg",23,GOLD,True)
        a.label(1855,117,'10 poloidal turns   /   Nb₃Sn at 4.2 K   /   Level 10',21,GRAY,True,'right')

def zoo(a,img):
    a.picture(img,55,50,1810,1018)
    a.shade(54,0,1812,145,1,0)
    a.shade(0,0,100,1080,1,0,True)
    a.shade(1820,0,100,1080,0,1,True)
    a.header(4,'Eight architectures from the search','135,400 campaign proposals     /     51,378 feasible     /     Seven campaign designs and the later 480-station result')
    for i,(key,name,small) in enumerate(zip(gallery,family,detail)):
        x=960+(i%4-1.5)*438.92
        y=548 if i<4 else 913
        a.rect(x-208,y-32,416,98,INK,.86)
        a.label(x,y,name,25,WHITE,True,'center')
        a.label(x,y+29,f"{score(key)} Wh/kg",21,CYAN,True,'center')
        a.label(x,y+55,small,18,GRAY,align='center')
    a.label(1858,62,'Normalized display sizes   /   Actual diameters on plinths',19,GRAY,align='right')

def bars(a,img):
    a.picture(img)
    a.shade(0,0,1920,270,1,0)
    a.header(6,'What would 20 Wh/kg take?')
    a.label(63,176,'Specific energy   /   Wh/kg',26,WHITE,True)
    a.label(63,217,'Eight selected milestones. The first four differ in capacity or material.',21,GRAY)
    a.label(73,281,'20 Wh/kg research target',20,CYAN,True)
    a.label(1120,176,'Assembly mass   /   tonnes',26,WHITE,True)
    a.label(1120,215,'Level 10   ·   approximately 36.68 MWh',21,GRAY)
    for x,name,c in [(1120,'Nb₃Sn',GOLD),(1282,'Matrix',MINT),(1432,'Carbon',FAINT),(1592,'Titanium',STEEL)]:
        a.rect(x,246,17,17,c)
        a.label(x+26,262,name,19,GRAY)
    for i,row in enumerate(timeline):
        x=960+(-15.62+2.33*i)*1920/36
        val=float(row['wh_kg'])
        y=540-(val*.5-5.8)*math.cos(.188)*1920/36
        a.rect(x-43,y+18,86,36,INK,.87)
        a.label(x,y+44,f'{val:.2f}',21,WHITE,True,'center')
        a.label(x,911,stages[i],18,WHITE,True,'center')
        if i>=4:
            x=960+(4.8+3.46*(i-4))*1920/36
            mass=float(row['mass_kg'])/1000
            y=540-(mass/300-5.8)*math.cos(.188)*1920/36
            a.label(x,y-37,f'{mass:,.1f}',22,WHITE,True,'center')
            a.label(x,911,row['stations']+' stn',19,WHITE,True,'center')
    a.shade(0,918,1920,33,0,1)
    a.rect(0,951,1920,39,INK)
    a.label(63,967,'100 MPa screen    /    468 rejected at levels 8–9    /    480 and 512 retained',21,GRAY,True)
    a.label(1858,967,'Mass gap    /    480 needs 235.3 t    ·    512 needs 250.6 t',21,CYAN,True,'right')

def plates(preview=False):
    out=R/('proofs' if preview else 'annotated')
    out.mkdir(exist_ok=True)
    for n in range(1,7):
        img=source(n,preview)
        art=Art(3840 if not preview and n<=2 else 2560)
        if n<=2: single(art,n,img)
        elif n in (3,5): twins(art,n,img)
        elif n==4: zoo(art,img)
        else: bars(art,img)
        art.footer(n)
        art.save(out/img.name)
        if n<=2 and not preview:
            for folder,src in [('raw',img),('annotated',out/img.name)]:
                dest=R/'2560'/folder
                dest.mkdir(parents=True,exist_ok=True)
                small=Art(2560)
                small.picture(src)
                small.save(dest/img.name)

def poster(preview=False):
    a=Art(3840)
    # The top register pairs the two physical scales. The lower register carries the evidence.
    a.picture(source(1,preview),475,-10,980,505,crop=True)
    a.shade(474,0,210,500,1,0,True)
    a.shade(1320,0,137,500,0,1,True)
    a.shade(474,414,982,84,0,1)
    a.picture(source(2,preview),1440,37,428,247,crop=True)
    a.rect(52,42,39,5,CYAN)
    a.label(106,51,'FLUXLAB   /   MAGNETIC ENERGY STORAGE',16,CYAN,True,mono=True)
    a.label(49,119,'The 480-station toroid',49,WHITE,True)
    a.label(47,224,'17.73',108,CYAN,True)
    a.label(341,219,'Wh/kg',37,CYAN,True)
    a.label(53,264,'Specific energy   /   Full solve at level 10',20,GRAY,True)
    for j,(k,v) in enumerate([('Stored magnetic energy','36.68 MWh'),('Assembly mass','2,069.2 t'),('Peak winding field','15.34 T'),('Bearing stress','92.3 MPa')]):
        y=314+39*j
        a.label(54,y,k,21,GRAY)
        a.label(454,y,v,21,WHITE,True,'right')
        a.line([(54,y+10),(454,y+10)],FAINT,.75,.5)
    a.label(973,470,'Ø 39.84 m    /    3 bundles    /    10 poloidal turns    /    Nb₃Sn at 4.2 K',18,GRAY,True,'center')
    a.label(1440,313,'Illustrative pack section    /    21.8% fill',17,GRAY)
    a.label(1440,363,'Why keep 512 stations?',27,WHITE,True)
    for j,txt in enumerate(['At 17.60 Wh/kg, the four-bundle option',
                             'lowers bearing stress to 75.9 MPa. It leads',
                             'at level 7 by 17.74 to 17.71 Wh/kg.']):
        a.label(1440,399+j*29,txt,20,GRAY,limit=425)
    a.line([(50,496),(1870,496)],FAINT,1.2,.8)
    for x in (591,1295): a.line([(x,522),(x,980)],FAINT,1,.42)
    for x,h in [(52,'01   /   Architecture'),(626,'02   /   Progress'),(1331,'03   /   Design limits')]:
        a.label(x,548,h,27,WHITE,True)
    a.label(52,585,'135,400 proposals    ·    51,378 feasible',20,CYAN,True)
    for x,h in [(52,'Design'),(452,'Peak T'),(557,'Wh/kg')]:
        a.label(x,626,h,16,FAINT,True,'left' if x==52 else 'right',mono=True)
    for i,(name,k) in enumerate(zip(family,gallery)):
        y=662+35*i
        c=CYAN if k=='g6' else WHITE
        a.line([(52,y-26),(557,y-26)],FAINT,.8,.39)
        a.label(52,y,name,19,c,k=='g6')
        a.label(451,y,f"{M[k]['peak_t']:.2f}",18,c,align='right',mono=True)
        a.label(557,y,score(k),18,c,align='right',mono=True)
    a.label(52,946,'Campaign ratings use adaptive meshes.',17,GRAY)
    a.label(52,970,'The 480-station row is a later full solve.',17,GRAY)
    a.label(626,585,'Specific energy   /   Wh/kg',18,CYAN,True)
    pts=[]
    for i,row in enumerate(timeline):
        x=655+i*82
        y=720-5.3*float(row['wh_kg'])
        pts.append((x,y))
        a.line([(x,y+6),(x,720)],FAINT,1,.45)
    a.line(pts,CYAN,2.4)
    for i,(x,y) in enumerate(pts):
        a.dot(x,y,4.8,CYAN)
        a.label(x,y-13,f"{float(timeline[i]['wh_kg']):.2f}",17,WHITE,True,'center')
        a.label(x,745,stages[i],15,GRAY,True,'center')
    a.label(626,792,'Assembly mass   /   tonnes at ~36.68 MWh',18,CYAN,True)
    for x,h,c in [(629,'Stn',GRAY),(806,'Nb₃Sn',GOLD),(918,'Matrix',MINT),(1033,'Carbon',GRAY),(1136,'Ti',STEEL),(1260,'Total',WHITE)]:
        a.label(x,827,h,16,c,True,'left' if x==629 else 'right')
    for i,r in enumerate(timeline[4:]):
        y=861+i*34
        a.line([(626,y-24),(1260,y-24)],FAINT,.8,.39)
        a.label(628,y,r['stations'],17,WHITE,mono=True)
        for x,k in zip((806,918,1033,1136,1260),('conductor','matrix','carbon','titanium','mass')):
            a.label(x,y,f"{float(r[k+'_kg'])/1000:,.1f}",17,CYAN if k=='mass' else WHITE,align='right',mono=True)
    lessons=[
        ('The material model sets a field limit', 'REBCO data stop at 8 T. The modeled Nb₃Sn cutoff is', '26.1 T at 4.2 K. Field and strain reduce usable current.'),
        ('Compression costs mass', 'T − C ≈ stored energy. Titanium needs 6.7× the mass', 'of carbon per unit of force × span before buckling.'),
        ('Support spacing matters', 'Pitch tuning added 52.8 t of struts. Ten turns saved', '527.2 t overall. Closer supports alone saved 106.8 t.'),
        ('Mesh refinement changes the decision', 'The 10.47 Wh/kg solenoid failed buckling at levels 8–10.', 'At 468 stations, 109.3 MPa exceeded the 100 MPa limit.'),
        ('20 Wh/kg remains a target', 'At fixed energy, 480 needs to lose 235.3 t and 512 needs', '250.6 t. Test shorter compression paths and count joints.')]
    for i,(title,l1,l2) in enumerate(lessons):
        y=589+i*82
        a.label(1331,y,title,19,CYAN if i in (0,4) else WHITE,True)
        a.label(1331,y+25,l1,17.5,GRAY,limit=533)
        a.label(1331,y+47,l2,17.5,GRAY,limit=533)
    a.footer(0)
    a.rect(1640,1000,265,70,INK)
    a.label(1864,1043,'SMES   /   2026',18,CYAN,align='right',mono=True)
    a.save((R/'proofs' if preview else R)/'fluxlab_executive_poster.png')

def ease(x):
    x=min(1,max(0,x))
    return x*x*(3-2*x)

def closing_card(a,f):
    phase=(f-CARD_START)/CARD_FADE
    # Dim the moving chart first, then bring in the supporting lines.
    shade=ease(phase*1.45)
    a.rect(0,0,1920,1080,INK,shade)
    for y,txt,size,c in [(309,'FLUXLAB    /    480 STATIONS    /    LEVEL 10',28,CYAN),
        (464,'17.73 Wh/kg    ·    36.68 MWh',82,WHITE),
        (554,'Bearing stress    /    92.3 MPa at 480 stations    ·    75.9 MPa at 512',33,GRAY),
        (679,'20 Wh/kg goal    /    235.3 t still to save',30,GOLD),
        (877,'Magnet assembly only. Auxiliary equipment excluded.',24,GRAY)]:
        opacity=ease(phase*1.15) if y<=464 else ease((phase-.26)/.74)
        a.label(960,y,txt,size,c,True,'center',alpha=opacity)
    a.line([(60,1039),(60+1800*f/FILM_FRAMES,1039)],CYAN,3,shade)

def hud(a,f):
    if f>=CARD_FULL:
        closing_card(a,f)
        return
    chapter=1+(f>120)+(f>264)+(f>408)
    start,stop=[(1,120),(121,264),(265,408),(409,SOURCE_FRAMES)][chapter-1]
    x=(f-start)/(stop-start)
    a.shade(0,0,1920,277 if chapter==4 else 171,.86 if chapter==4 else .84,0)
    a.label(62,64,'FLUXLAB    /    SMES',23,CYAN,True,mono=True)
    a.label(1858,64,f'0{chapter}   /   04',20,WHITE,True,'right',True)
    a.line([(60,1039),(1860,1039)],FAINT,2,.48)
    a.line([(60,1039),(60+1800*f/FILM_FRAMES,1039)],CYAN,3)
    if chapter<4:
        a.shade(0,765,1920,268,0,.97)
        a.rect(0,1033,1920,47,INK,.97)
        y=934+18*(1-ease(x*7))
        if chapter==1:
            title='A 39.84 m superconducting magnet'
            sub='480 support stations   /   3 Nb₃Sn bundles   /   36.68 MWh stored magnetic energy'
            metric='17.73 Wh/kg'
            caption='Specific energy   ·   magnet assembly'
        elif chapter==2:
            title='Inside the winding pack'
            sub='Bronze-route cable in epoxy   /   Carbon beam and titanium saddle   /   Illustrative section'
            metric='21.8% fill'
            caption='1.38 × 0.68 m pack'
        else:
            title='How the truss carries the load'
            sub='For equal force × span, titanium struts need 6.7× the mass of carbon ties before buckling.'
            metric='C/E = 0.361'
            caption='Compression force × span / energy'
            if x>.18:
                for x0,color,txt in [(65,CYAN,'Carbon tension'),(328,RED,'Titanium compression')]:
                    a.dot(x0+7,134,7,color)
                    a.label(x0+29,142,txt,25,color,True)
        a.label(60,y,title,52,WHITE,True,limit=1240)
        a.label(63,y+54,sub,26,GRAY,limit=1220)
        a.label(1858,y,metric,51,CYAN,True,'right')
        a.label(1858,y+54,caption,24,GRAY,False,'right')
    else:
        a.label(62,144,'The path to 20 Wh/kg',51,WHITE,True)
        a.label(63,194,'Specific energy   /   Wh/kg',25,GRAY)
        a.label(1856,135,'Matched energy   /   ~36.68 MWh',26,WHITE,True,'right')
        a.label(1856,183,'2,652.8 t   →   2,069.2 t at 480 stations',24,GRAY,align='right')
        scale=1920/(39.6-3.6*ease(x))
        angle=.255-.067*ease(x)
        for i,row in enumerate(timeline):
            xpos=960+(-15.62+2.33*i)*scale
            val=float(row['wh_kg'])
            y=540-(val*.5-5.7)*math.cos(angle)*scale
            alpha=ease((x-.066*i-.123)*22)
            a.rect(xpos-45,y+19,90,41,INK,alpha*.86)
            a.label(xpos,y+49,f'{val:.2f}',22,WHITE,True,'center',alpha=alpha)
            a.label(xpos,908,stages[i],19,WHITE,True,'center')
        a.shade(0,911,1920,98,0,.98)
        a.rect(0,1009,1920,71,INK,.98)
        a.label(66,986,'Solenoid benchmark    /    10.47 Wh/kg at level 7    /    failed at level 10',24,RED,True)
        a.label(1854,984,'20 Wh/kg goal    /    235.3 t still to save',27,CYAN,True,'right')
        a.label(108,283,'20 Wh/kg goal',22,CYAN,True)
        for j,row in enumerate(timeline[4:]):
            xpos=960+(4.8+3.46*j)*scale
            a.label(xpos,908,row['stations']+' stn',19,WHITE,True,'center')
        if f>=CARD_START:
            closing_card(a,f)

def proof_movie():
    folder=R/'proofs'
    folder.mkdir(exist_ok=True)
    for f in (1,60,120,121,192,264,265,336,408,409,468,486,528,FILM_FRAMES):
        a=Art(1920)
        if f<CARD_FULL:
            a.picture(R/'preview'/f'F{f if f!=486 else SOURCE_FRAMES:04d}.png')
        hud(a,f)
        a.save(folder/f'F{f:04d}.png')

def encode():
    paths=[R/'frames'/f'F{f:04d}.png' for f in range(1,SOURCE_FRAMES+1)]
    for p in paths:
        with p.open('rb') as fp:
            hdr=fp.read(24)
            assert hdr[16:24]==bytes.fromhex('0000078000000438'),p
            fp.seek(-8,2)
            assert fp.read(4)==b'IEND',p
    dst=R/'fluxlab_showcase.mp4'
    tmp=R/'fluxlab_showcase.partial.mp4'
    cmd=['ffmpeg','-y','-hide_banner','-loglevel','warning','-f','rawvideo','-pix_fmt','bgra',
         '-s','1920x1080','-r','24','-i','pipe:0','-an','-c:v','libx264','-crf','18',
         '-pix_fmt','yuv420p','-threads','6','-movflags','+faststart',
         '-metadata','title=FluxLab | Magnetic energy storage',str(tmp)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for f in range(1,FILM_FRAMES+1):
            a=Art(1920)
            if f<CARD_FULL:
                a.picture(paths[f-1])
            for cut in (120,264,408):
                if cut-6<f<=cut:
                    a.picture(paths[cut],alpha=.5*ease((f-cut+6)/6))
                elif cut<f<=cut+6:
                    a.picture(paths[cut-1],alpha=.5*(1-ease((f-cut)/6)))
            hud(a,f)
            a.s.flush()
            proc.stdin.write(a.s.get_data())
        proc.stdin.close()
        assert proc.wait()==0
    tmp.replace(dst)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--proof',action='store_true')
    parser.add_argument('--stills',action='store_true')
    parser.add_argument('--video',action='store_true')
    opt=parser.parse_args()
    if not opt.video or opt.stills:
        plates(opt.proof)
        poster(opt.proof)
    if opt.proof: proof_movie()
    elif opt.video or not opt.stills: encode()
