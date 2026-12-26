"""Comparative studio sets. Use shared orthographic projection for equal image scales."""
import math
from geometry import Model, DATA, assembly
from shaders import mode

def exhibits(s,cam,plate,mats,env):
    from build_scenes import orbit,studio,lighting
    cam.data.type='ORTHO'
    if plate in (3,5):
        cam.data.ortho_scale=98
        orbit(cam,0,.545,110,-2.1)
        studio(env,-4.25,102)
        lighting(s,1.42)
        for i,key in enumerate(('02' if plate==3 else 'g6','g6' if plate==3 else 'g61')):
            info=DATA['results'][key]
            x=24*(2*i-1)
            diameter=info['diameter']
            model=Model(mats,key+' / Level '+str(info['level']),(x,0,0),39.84/diameter)
            assembly(model,key)
            plinth=Model(mats,'Stand '+key,(x,0,-3.91))
            plinth.lathe('Dais',.001,21.36,.62,0,'plinth')
            plinth.torus('Dais inlay',21.33,.036,'ring',.23)
            plinth.torus('Rim',20.92,.026,'ring',.317)
            if key=='02':
                # Locate the former's inward-load boundary at its actual inner radius.
                model.torus('Inner former edge',10-.42554062112433205,.026,'ring',1.39,arc=262,start=-48)
        if plate==3: mode(1)
    elif plate==4:
        cam.data.ortho_scale=48
        elev=.447
        orbit(cam,0,elev,83,0)
        studio(env,-6.42,80)
        lighting(s,.99)
        s.view_settings.exposure=-.6
        for i,key in enumerate(('04','10','14','07','13','08','06','g6')):
            a=DATA['results'][key]
            scale=9.1/a['diameter']
            x=(i%4-1.5)*11.64
            y=7.4 if i<4 else -7.4
            z=((5.04 if i<4 else -5.17)-y*math.sin(elev))/math.cos(elev)
            m=Model(mats,'Exhibit '+key,(x,y,z),scale)
            assembly(m,key)
            base=z-a['height']*scale*.5-.02
            q=Model(mats,'Plinth '+key,(x,y,base))
            q.lathe('Pedestal',.005,4.58,base+6.42,-(base+6.42)/2,'graphite')
            q.lathe('Brushed plinth',.005,4.98,.57,-.285,'plinth')
            q.lathe('Step',.005,4.73,.05,-.005,'graphite')
            q.torus('Inlay',4.94,.022,'ring',-.07)
            q.box('Nameplate',(0,-4.95,-.26),(3.6,.23,.53),'plinth',.07)
            q.type(f"Ø {a['diameter']:.2f} m",(0,-5.085,-.26),.407,'white',math.pi/2)
    else:
        cam.data.ortho_scale=36
        orbit(cam,0,.188,74,5.8)
        studio(env,-.7,42)
        lighting(s,.70,(0,0,3))
        timeline=DATA['tables']['timeline']
        # Each station on the left is .5 m per Wh/kg. The independent stack scale is 300 t/m.
        for i,r in enumerate(timeline):
            x=-15.62+2.33*i
            h=float(r['wh_kg'])*.50
            mat=['rebco','nbti','nbti','bronze','bronze','bronze','bronze','bronze'][i]
            env.box('Step '+r['stage'],(x,0,h*.5),(1.64,2.54,h),mat,.04)
            env.box('Cap '+r['stage'],(x,0,h+.025),(1.64,2.54,.05),'ice' if i>=6 else 'ring')
            env.box('Base',(x,0,-.235),(1.86,2.75,.47),'plinth',.06)
        env.box('Goal / 20 Wh per kg',(-7.43,0,10),(18.37,2.82,.025),'ice')
        for i,r in enumerate(timeline[-4:]):
            x=4.8+3.46*i
            env.box('Tare',(x,0,-.235),(2.7,2.94,.47),'plinth',.06)
            z=0
            for k,mat in zip(('conductor_kg','matrix_kg','carbon_kg','titanium_kg'),('bronze','epoxy','carbon','titanium')):
                h=float(r[k])/300000
                env.box(k+' / '+r['stations'],(x,0,z+h*.5),(2.38,2.65,h),mat,.029)
                z+=h
