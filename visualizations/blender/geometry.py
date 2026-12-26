"""FluxLab SI geometry. Quads and loop UVs are assembled in contiguous NumPy buffers."""
from pathlib import Path
import math, json, hashlib
from package_inputs import read_bytes
import bpy
import numpy as np
from mathutils import Vector, Quaternion

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
DATA=json.loads((BASE/'cache/summary_data.json').read_bytes())
PI=math.pi
TAU=2*PI
Z=np.array([0.,0.,1.])

def result(key):
    entry=DATA['results'][key]
    data=read_bytes(ROOT/entry['file'])
    assert hashlib.sha256(data).hexdigest()==entry['sha256'], 'ResultSet changed, rerun extract_data.py'
    return json.loads(data)

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-14)

def frames(p,closed=True):
    """src/em.rs transport_frames, including periodic holonomy correction."""
    d=np.roll(p,-1,axis=0)-np.roll(p,1,axis=0)
    if not closed: d[0],d[-1]=p[1]-p[0],p[-1]-p[-2]
    t=unit(d)
    u=np.zeros_like(t)
    u[0]=unit(np.cross([0,1,0] if abs(t[0,2])>.9 else Z,t[0]))
    k=np.cross(t,np.roll(t,-1,axis=0))
    den=1+np.sum(t*np.roll(t,-1,axis=0),axis=1)
    def step(i):
        c=np.cross(k[i],u[i])
        return u[i]+c+np.cross(k[i],c)/den[i]
    for i in range(len(t)-1): u[i+1]=step(i)
    if closed:
        last=step(-1)
        twist=np.arctan2(t[0]@np.cross(last,u[0]),last@u[0])
        phi=np.arange(len(t))[:,None]*twist/len(t)
        u=u*np.cos(phi)+np.cross(t,u)*np.sin(phi)
        assert np.max(abs(np.linalg.norm(u,axis=1)-1))<1e-8
    return u,np.cross(t,u),t

def rect(w,h,b=.024):
    x,y=w/2,h/2
    c=min(w,h)*b
    return np.array([[x,-y+c],[x,y-c],[x-c,y],[-x+c,y],[-x,y-c],[-x,-y+c],[-x+c,-y],[x-c,-y]])

def circle(n):
    ang=np.arange(n)*TAU/n
    return np.stack((np.cos(ang),np.sin(ang)),1)

def samples(p,u,v,section):
    return p[:,None]+u[:,None]*section[None,:,0,None]+v[:,None]*section[None,:,1,None]

def sweep_arrays(rings,closed=False,cap=True):
    # [part, station, perimeter vertex, xyz]
    k,n,m,_=rings.shape
    idx=np.arange(k*n*m,dtype=np.int32).reshape(k,n,m)
    j=np.roll(idx,-1,axis=2)
    faces=np.stack((idx,j,np.roll(j,-1,axis=1),np.roll(idx,-1,axis=1)),axis=-1)
    if not closed: faces=faces[:,:-1]
    du=np.linalg.norm(np.diff(rings[:,0],axis=1,append=rings[:,0,:1]),axis=-1)
    us=np.pad(du.cumsum(1),((0,0),(1,0)))
    mid=rings.mean(axis=2)
    ds=np.linalg.norm(np.diff(mid,axis=1,append=mid[:,:1] if closed else np.empty((k,0,3))),axis=-1)
    vs=np.pad(ds.cumsum(1),((0,0),(1,0)))
    uv=np.empty((*faces.shape,2),np.float32)
    for l,(a,b) in enumerate(((0,0),(1,0),(1,1),(0,1))):
        uv[:,:,:,l,0]=us[:,None,a:a+m]
        uv[:,:,:,l,1]=vs[:,b:b+faces.shape[1],None]
    caps=np.stack((idx[:,0,::-1],idx[:,-1]),axis=1).reshape(-1,m) if cap and not closed else None
    return rings.reshape(-1,3),faces.reshape(-1,4),uv.reshape(-1,2),caps

def mesh(name,verts,faces,uv=None,caps=None,smooth=False,attrs=None,point=None):
    me=bpy.data.meshes.new(name)
    n=len(faces)
    loops=faces.ravel()
    starts=np.arange(0,loops.size,faces.shape[1])
    if caps is not None:
        starts=np.r_[starts,loops.size+np.arange(len(caps))*caps.shape[1]]
        loops=np.r_[loops,caps.ravel()]
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co',np.ascontiguousarray(verts,dtype='f').ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index',np.ascontiguousarray(loops,dtype='i'))
    me.polygons.add(len(starts))
    me.polygons.foreach_set('loop_start',np.ascontiguousarray(starts,dtype='i'))
    me.update(calc_edges=True)
    if smooth:
        me.polygons.foreach_set('use_smooth',np.arange(len(starts))<n)
    if uv is not None:
        layer=me.uv_layers.new(name='Tow / m')
        if caps is not None:
            q=verts[caps]
            axis=unit(q[:,1]-q[:,0])
            norm=unit(np.cross(axis,q[:,2]-q[:,0]))
            coords=np.stack((axis,np.cross(norm,axis)),axis=-1)
            cuv=np.matmul(q-q[:,:1],coords)
            uv=np.vstack((uv,cuv.reshape(-1,2)))
        layer.uv.foreach_set('vector',np.ascontiguousarray(uv,dtype='f').ravel())
    for fields,domain in ((attrs,'FACE'),(point,'POINT')):
        for k,values in (fields or {}).items():
            a=me.attributes.new(k,'FLOAT',domain)
            a.data.foreach_set('value',np.ascontiguousarray(values,dtype='f').ravel())
    return bpy.data.objects.new(name,me)

class Model:
    def __init__(self,mats,label,offset=(0,0,0),scale=1):
        self.m=mats
        self.group=bpy.data.collections.new(label)
        bpy.context.scene.collection.children.link(self.group)
        self.root=bpy.data.objects.new(label,None)
        self.group.objects.link(self.root)
        self.root.location=offset
        self.root.scale=(scale,)*3
        self.root.empty_display_size=.01
    def add(self,o,material):
        self.group.objects.link(o)
        o.parent=self.root
        o.data.materials.append(self.m[material])
        return o
    def sweep(self,name,rings,mat,closed=False,smooth=False,cap=True,point=None,attrs=None):
        if rings.ndim==3: rings=rings[None]
        return self.add(mesh(name,*sweep_arrays(rings,closed,cap),smooth=smooth,point=point,attrs=attrs),mat)
    def box(self,name,c,dim,mat,bevel=.02,quat=None):
        x,y,z=dim
        r=np.array([[[-x/2,-y/2,a],[x/2,-y/2,a],[x/2,y/2,a],[-x/2,y/2,a]] for a in (-z/2,z/2)])
        o=self.sweep(name,r,mat)
        o.location=c
        if quat is not None:
            o.rotation_mode='QUATERNION'
            o.rotation_quaternion=quat
        if bevel:
            mod=o.modifiers.new('Tool radius','BEVEL')
            mod.width=min(dim)*bevel
            mod.segments=3
            mod.harden_normals=True
        return o
    def lathe(self,name,ri,ro,h,z,mat,arc=360,start=-34,center=(0,0,0),axis=(0,0,1),n=192):
        ang=np.radians(np.linspace(start,start+arc,n,endpoint=arc!=360))
        radial=np.stack([np.cos(ang),np.sin(ang),np.zeros(n)],axis=-1)
        section=rect(ro-ri,h,.018)
        # The section is in (radial, -Z) so its normal follows increasing angle.
        r=samples(radial*((ri+ro)*.5),radial,np.tile(-Z,(n,1)),section)
        o=self.sweep(name,r,mat,closed=arc==360,smooth=True)
        o.location=Vector(center)+Vector((0,0,z))
        o.rotation_mode='QUATERNION'
        o.rotation_quaternion=Vector((0,0,1)).rotation_difference(Vector(axis))
        # Keep highlights along the turned sides, with hard edges across the chamfers.
        o.data.set_sharp_from_angle(angle=.45)
        return o
    def torus(self,name,R,r,mat,z=0,arc=360,start=0,n=288,m=10):
        a=np.radians(np.linspace(start,start+arc,n,endpoint=arc!=360))
        u=np.stack([np.cos(a),np.sin(a),np.zeros(n)],axis=-1)
        q=samples(R*u+Z*z,u,np.tile(-Z,(n,1)),circle(m)*r)
        return self.sweep(name,q,mat,closed=arc==360,smooth=True)
    def rods(self,name,links,radii,mat,sides=10,fields=None,profile=None):
        p=np.array(links,dtype=float)
        r=np.broadcast_to(radii,(len(p),))
        t=unit(p[:,1]-p[:,0])
        u=unit(np.cross(t,np.where(abs(t[:,2:])>.91,[0,1,0],Z)))
        v=np.cross(t,u)
        section=circle(sides)
        delta=r[:,None,None]*(u[:,None]*section[None,:,0,None]+v[:,None]*section[None,:,1,None])
        if profile is None: rings=p[:,:,None]+delta[:,None]
        else:
            rings=np.stack([(p[:,0]+a*(p[:,1]-p[:,0]))[:,None]+b*delta for a,b in profile],1)
        attrs={k:np.r_[np.repeat(x,sides*(rings.shape[1]-1)),np.repeat(x,2)] for k,x in (fields or {}).items()}
        return self.sweep(name,rings,mat,smooth=True,attrs=attrs)
    def type(self,txt,pos,size,mat='white',angle=PI/2):
        d=bpy.data.curves.new('Inscription','FONT')
        d.body=txt
        d.size=size
        d.align_x='CENTER'
        d.align_y='CENTER'
        d.extrude=.0005
        d.space_character=1.1
        o=self.add(bpy.data.objects.new(txt,d),mat)
        o.location=pos
        o.rotation_euler.x=angle
        return o

def truss(model,r,macro=False):
    pack=r['packs'][0]
    for kind,mat,label in [('winding beam','beam','Carbon_Winding_Beams'),('tension tie','tie','Carbon_Tension_Ties'),('compression strut','strut','Titanium_Compression_Struts')]:
        members=[m for m in r['structures'] if m['kind']==kind and m['outer']>=.002]
        if macro:
            # Isolate connections on the exposed station and its neighbours.
            members=[m for m in members if min(math.dist(x,r['paths'][0][16]) for x in m['link'])<2.05 and min(x[1] for x in m['link'])>.38]
        if not members: continue
        keys=('outer','height','stress_pa','mass')
        rad,length,sigma,kg=np.array([[m[k] for k in keys] for m in members]).T
        links=np.array([m['link'] for m in members])
        assert np.allclose(np.linalg.norm(links[:,1]-links[:,0],axis=1),length)
        strength=552e6 if mat=='strut' else 1312e6
        if mat=='strut' and pack['support']['id']=='stainless':
            strength=pack['support']['compressive']/1.5
        fields=dict(stress_mpa=sigma/1e6,utilization=abs(sigma)/strength,radius_m=rad,length_m=length,
                    is_primary=(mat=='beam')*np.ones(len(kg)),member_kg=kg,member_id=np.arange(len(kg)))
        if mat=='beam':
            # 'outer' is a clearance radius. Recover the actual rectangular beam depth.
            width=pack['build']
            depth=kg/(width*length*pack['reinforcement']['density'])
            assert np.allclose(rad,np.hypot(width,depth)/2)
            t=unit(links[:,1]-links[:,0])
            addresses={}
            for path in r['paths']:
                path=np.asarray(path[:-1])
                axes=frames(path)[0]
                for p,a in zip(path,axes): addresses[tuple(p)]=a
            u=np.array([addresses.get(tuple(x),[0.,0.,1.]) for x in links[:,0]])
            # Station interpolation can fall between display samples.
            for i,x in enumerate(links[:,0]):
                if tuple(x) not in addresses:
                    path=np.array(r['paths'][members[i]['coil']][:-1])
                    j=np.argmin(np.linalg.norm(path-x,axis=1))
                    u[i]=addresses[tuple(path[j])]
            v=unit(np.cross(t,u))
            u=np.cross(v,t)
            section=rect(1,1,.035)
            delta=(u[:,None]*width*section[None,:,0,None]+v[:,None]*depth[:,None,None]*section[None,:,1,None])
            rings=links[:,:,None]+delta[:,None]
            attrs={k:np.r_[np.repeat(x,8),np.repeat(x,2)] for k,x in fields.items()}
            o=model.sweep(label,rings,mat,attrs=attrs)
        else:
            use='stainless' if mat=='strut' and pack['support']['id']=='stainless' else mat
            o=model.rods(label,links,rad,use,24 if macro else 10,fields)
            if macro:
                ids=rad>.009
                if ids.any():
                    model.rods('Shouldered clevis collars',np.concatenate((links[ids],links[ids,::-1])),np.tile(rad[ids],2),'titanium',24,profile=[
                        (0,1.32),(.02,1.52),(.085,1.52),(.10,1.17),(.11,1.12)])
        o['members']=len(members)
        o['retained kg']=float(sum(kg))

def assembly(model,key,cut=False):
    r=result(key)
    p=r['packs'][0]
    mat='nb3sn' if key in ('08','g6','g61','six','ten','match') else ('rebco' if key=='10' else 'nbti')
    for i,(a,path) in enumerate(zip(r['packs'],r['paths'])):
        pts=np.array(path[:-1])
        u,v,t=frames(pts)
        rings=samples(pts,u,v,rect(a['build'],a['height']))
        model.sweep(f'{key} / bundle {i+1:02d}',rings,mat,True)
        if a['helix']:
            R=a['helix'][0]
            half=math.hypot(a['height'],a['build'])/2
            for side,thick in ((1,a['band']),(-1,a['former'])):
                rad=a['radius']+side*(half+thick/2)
                # Section the thin tributary toroidal shell to expose the helical turns.
                for s in (-1,1): model.torus('Helical membrane',R,rad+s*thick/2,'titanium',arc=92/len(r['packs']),start=30+92*i/len(r['packs']),n=48,m=64)
    if p.get('path'):
        truss(model,r)
        return
    for a in r['packs']:
        if a['helix']: continue
        coax=abs(a['axis'][2])>.99999
        args=dict(center=a['center'],axis=a['axis'],n=192 if coax else 96)
        ri=a['radius']
        ro=ri+a['build']
        h=a['height']
        angle=258 if coax else 360
        # Nested cuts expose the underlying winding without inflating the thin band.
        model.lathe('Stabilized winding',ri,ro,h,0,mat,angle,-44,**args)
        model.lathe('Tension band',ro,ro+a['band'],h,0,a['reinforcement']['id'],242 if coax else 270,-28,**args)
        if not coax: model.lathe('Inner former',ri-a['former'],ri,h,0,a['support']['id'],**args)
        if coax:
            for z in np.linspace(-h*.48,h*.48,26):
                model.lathe('Winding strata',ri,ro,h*.004,z,'graphite',angle,-44.07,**args)
    for s in r['structures']:
        mat2='core' if p['support']['id']=='titanium' else p['support']['id']
        arc=110 if s['kind'] in ('diaphragm','plate') and s['z']>0 else 262
        model.lathe(s['kind'],max(.0001,s['inner']),s['outer'],s['height'],s['z'],mat2,arc,32 if arc==110 else -48)

def field(model):
    groups=json.loads((BASE/'cache/flux.json').read_bytes())
    for i,path in enumerate(groups):
        if i not in (0,2,5,7,11,13,16,18,20,22,24,25,26,27,28,29,31,34): continue
        # Some peripheral lines lap a local flux tube repeatedly. Show one continuous arc.
        a=np.asarray(path if i<24 else path[405:830])
        p=a[:,:3]
        u,v,_=frames(p,False)
        taper=np.clip(np.sin(np.linspace(0,PI,len(p)))*7,.03,1)
        width=(.023 if i<24 else .016)*taper
        q=samples(p,u*width[:,None],v*width[:,None],circle(6))
        line=model.sweep(f'Field line {i+1:02d}',q,'flux',smooth=True,cap=False,point={'b_tesla':np.repeat(a[:,3],6)})
        line.visible_shadow=False
        line.visible_diffuse=False
    model.torus('Bore / energy volume',17.83978,1.13,'haze',m=32)

def macro(model):
    """60 degree inspection window in bundle 1. Sub-bundle distribution is illustrative."""
    r=result('g6')
    a=r['packs'][0]
    p=np.array(r['paths'][0][:-1])
    u,v,t=frames(p)
    w,h=a['build'],a['height']
    # Interpolate the exact 60-degree boundary on the last intersected path chord.
    end=5*len(p)/6
    j=int(end)
    def clipped(sec,start):
        q=samples(p,u,v,sec)
        return np.concatenate((q[start:j+1],[(1-end+j)*q[j]+(end-j)*q[j+1]]))
    model.sweep('Pack / 60° window',clipped(rect(w,h),16),'nb3sn')
    model.sweep('Resin block',clipped(rect(w,h),6)[:11],'epoxy')
    # Partial carbon wrap around the revealed pack, with inset edge rails.
    for k in (-1,1):
        for side in (-1,1):
            section=rect(.057,.049)+[k*(w/2-.02),side*h/2]
            model.sweep('Longitudinal beam edge',clipped(section,6)[:40],'beam')
        finish='top_panel' if k==1 and 'top_panel' in model.m else 'beam'
        model.sweep('Beam casing',clipped(rect(w,.045)+[0,k*(h/2+.023)],10)[:24],finish)
    # Equal-area parallel round sub-bundles respect the supplied homogenized fill.
    nx,ny=12,6
    radius=math.sqrt(DATA['results']['g6']['fill']*w*h/(nx*ny*PI))
    centers=[((i+.5-nx/2)*w/nx,(j+.5-ny/2)*h/ny) for i in range(nx) for j in range(ny)]
    cables=[]; cores=[]; edges=[]
    for x,y in centers:
        sec=circle(24)*radius+[x,y]
        cables.append(samples(p[:8],u[:8],v[:8],sec))
        for dx,dy in [[0,0],*(circle(6)*radius*.59)]:
            origin=p[0]+u[0]*(x+dx)+v[0]*(y+dy)
            cores.append([origin-.002*t[0],origin+.001*t[0]])
        a0=np.linspace(0,TAU*1.3,46)
        for phase in np.arange(0,TAU,TAU/9):
            distance=a0*.076
            ij=(distance/np.linalg.norm(p[1]-p[0])).astype(int)
            f=(distance/np.linalg.norm(p[1]-p[0])-ij)[:,None]
            curve=p+(x*u+y*v)
            q=curve[ij]*(1-f)+curve[ij+1]*f+radius*(np.cos(a0+phase)[:,None]*u[ij]+np.sin(a0+phase)[:,None]*v[ij])
            edges.append(samples(q,u[ij],v[ij],circle(6)*.00145))
    model.sweep('Nb₃Sn / 21.8% section',np.array(cables),'bronze',smooth=True)
    model.sweep('Helical strand relief',np.array(edges),'nbti',smooth=True)
    model.rods('Strand faces',cores,radius*.263,'titanium',12)
    # Machined cradle and clevis, anchored to winding beam station 2.
    i=16
    for k in (-1,1):
        for sec in (rect(.083,h+.225,.10)+[k*(w/2+.046),0],rect(w+.14,.052,.12)+[0,k*(h/2+.084)]):
            model.sweep('Ti saddle',samples(p[i-1:i+2],u[i-1:i+2],v[i-1:i+2],sec),'titanium')
        for y in np.linspace(-h*.48,h*.48,4):
            c=p[i]+u[i]*k*(w/2+.086)+v[i]*y
            end=c+k*u[i]*.039
            model.rods('Saddle bolt',[[c,end]],.058,'plinth',24,profile=[(0,1),(.32,1),(.44,.86),(.88,.86),(1,.74)])
            model.rods('Hex recess',[[end,end+k*u[i]*.002]],.023,'graphite',6)
    truss(model,r,macro=True)
    return p[9],unit(-t[0]-1.58*u[0]+1.02*v[0]),v[0]

def engineer(model,x,y,z):
    base=np.array([x,y,z])
    def link(name,a,b,r,mat='graphite',profile=None):
        return model.rods(name,[[base+a,base+b]],r,mat,16,profile=profile)
    link('Jacket',[0,0,.83],[0,0,1.51],.188,profile=[(0,.76),(.24,.84),(.9,1),(1,.63)])
    link('Reflector',[0,0,1.27],[0,0,1.31],.19,'ring')
    link('Head',[0,0,1.49],[0,0,1.77],.105,profile=[(0,.55),(.25,.89),(.78,1),(1,.6)])
    link('Helmet',[0,0,1.70],[0,0,1.80],.124,'titanium',[(0,1.11),(.18,1.12),(.34,1),(.8,.8),(1,.27)])
    for s in (-1,1):
        link('Arm',[.195*s,0,1.415],[.26*s,.01,1.125],.064)
        link('Forearm',[.26*s,.01,1.125],[.26*s,.094,.88],.052)
        link('Leg',[.08*s,0,.947],[.145*s,-.025*s,.08],.086,profile=[(0,1.11),(.5,.88),(.76,.92),(1,.66)])
        model.box('Boot',base+[.145*s,.043-.025*s,.065],[.145,.262,.13],'graphite',.14)

def stage(model):
    floor=-3.58
    for r in (5,10,15,20):
        model.torus(f'R = {r} m',r,.012,'ring',floor,n=384,m=6)
        for a in (-1.27,-.48,2.2):
            model.type(f'R {r:02} m',((r+.32)*math.cos(a),(r+.32)*math.sin(a),floor+.002),.305,'ring',0).rotation_euler.z=a+PI/2
    for i in range(120):
        a=i*TAU/120
        model.box('Datum',((20.19)*math.cos(a),20.19*math.sin(a),floor+.001),
                  [.27 if i%5==0 else .10,.025,.002],'ring',0).rotation_euler.z=a
    engineer(Model(model.m,'03 / Scale figure'),2.6,-20.68,floor)
