"""Blender 5.2 CLI. Run after extract_data.py. With --anim, render individual resumable frames."""
from pathlib import Path
import sys,os,math,argparse,time,json
import bpy
import numpy as np
from mathutils import Vector,Matrix
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
import shaders as sh
import geometry as g
from geometry import Model,PI,TAU,DATA

R=BASE/'renders'
STEMS=['','01_hero_champion_480','02_cutaway_anatomy_macro','03_virial_stress_paradigm_shift',
       '04_architecture_zoo_gallery','05_480_vs_512_cochampions','06_milestone_evolution_sculpture']

def device():
    p=bpy.context.preferences.addons['cycles'].preferences
    p.refresh_devices()
    for api in ('OPTIX','CUDA'):
        if any(d.type==api for d in p.devices):
            p.compute_device_type=api
            for d in p.devices:
                d.use=d.type==api
                if d.use: print('RENDER DEVICE',api,d.name,flush=True)
            return api
    print('RENDER DEVICE CPU')
    return 'CPU'

def settings(s,mode,anim,api):
    preview=mode=='preview'
    r=s.render
    r.engine='CYCLES'
    c=s.cycles
    c.device='CPU' if api=='CPU' else 'GPU'
    r.resolution_x,r.resolution_y=(960,540) if preview else ((1920,1080) if anim else (2560,1440))
    r.resolution_percentage=100
    r.image_settings.file_format='PNG'
    r.image_settings.color_mode='RGB'
    r.image_settings.color_depth='8'
    r.image_settings.compression=15
    r.use_persistent_data=anim
    r.fps=24
    c.samples=32 if preview else (96 if anim else 192)
    c.use_adaptive_sampling=True
    c.adaptive_threshold=.04 if preview else (.02 if anim else .012)
    c.adaptive_min_samples=4 if preview else (6 if anim else 12)
    c.use_denoising=True
    c.denoiser='OPTIX' if preview and api=='OPTIX' else 'OPENIMAGEDENOISE'
    c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.denoising_prefilter='ACCURATE'
    c.denoising_use_gpu=api!='CPU'
    s.view_layers[0].use_pass_normal=True
    s.view_layers[0].use_pass_diffuse_color=True
    c.max_bounces=8
    c.diffuse_bounces=4
    c.glossy_bounces=4
    c.transmission_bounces=6
    c.volume_bounces=2
    c.transparent_max_bounces=8
    c.sample_clamp_indirect=10
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=-.22
    s.unit_settings.system='METRIC'

def compositor(s):
    tree=bpy.data.node_groups.new('Highlight bloom • edge falloff','CompositorNodeTree')
    s.compositing_node_group=tree
    tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    layers=tree.nodes.new('CompositorNodeRLayers')
    glare=tree.nodes.new('CompositorNodeGlare')
    for k,v in {'Type':'Fog Glow','Threshold':2.05,'Strength':.20,'Size':.59}.items(): glare.inputs[k].default_value=v
    tree.links.new(layers.outputs['Image'],glare.inputs['Image'])
    mask=tree.nodes.new('CompositorNodeEllipseMask')
    mask.inputs['Size'].default_value=(1.06,.65)
    blur=tree.nodes.new('CompositorNodeBlur')
    blur.inputs['Size'].default_value=(200,200)
    tree.links.new(mask.outputs[0],blur.inputs[0])
    mix=tree.nodes.new('ShaderNodeMix')
    mix.data_type='RGBA'
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.11
    tree.links.new(glare.outputs[0],mix.inputs[6])
    tree.links.new(blur.outputs[0],mix.inputs[7])
    out=tree.nodes.new('NodeGroupOutput')
    tree.links.new(mix.outputs[2],out.inputs[0])
    sh.arrange(tree)

def aim(o,pos,target,up=None):
    o.location=pos
    o.rotation_mode='QUATERNION'
    z=(Vector(pos)-Vector(target)).normalized()
    x=Vector((0,0,1) if up is None else up).cross(z).normalized()
    o.rotation_quaternion=Matrix([x,z.cross(x),z]).transposed().to_quaternion()

def camera(s):
    cam=bpy.data.objects.new('Camera / optical bench',bpy.data.cameras.new('Cinema 36'))
    s.collection.objects.link(cam)
    s.camera=cam
    cam.data.clip_end=650
    cam.data.clip_start=.025
    cam.data.lens=61
    return cam

def lighting(s,scale=1,focus=(0,0,0)):
    world=bpy.data.worlds.new('Cold chamber')
    s.world=world
    if not world.node_tree: world.use_nodes=True
    bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.19,.26,.41,1)
    bg.inputs['Strength'].default_value=.38
    def area(name,loc,w,h,power,tint):
        l=bpy.data.lights.new(name,'AREA')
        l.shape='RECTANGLE'
        l.size=w*scale
        l.size_y=h*scale
        l.energy=power*scale**2
        l.color=tint
        o=bpy.data.objects.new(name,l)
        s.collection.objects.link(o)
        aim(o,np.array(loc)*scale+focus,focus)
    area('6200 K  /  overhead',(-5,-2,25),31,12,16000,(.88,.94,1))
    area('4600 K  /  rake',(-25,-20,13),16,5,21000,(1,.71,.445))
    area('8000 K  /  rim',(7,22,14),35,3,31000,(.31,.67,1))
    area('Steel strip',(28,-5,7),4,18,12500,(.68,.84,1))
    area('Front bounce',(0,-28,4),27,3,4200,(.72,.84,1))

def studio(m,floor,width):
    m.box('Slate floor',(0,0,floor-.12),(480,480,.24),'floor',0)
    # Curved sweep with a soft strip grazing the rear wall.
    a=np.linspace(0,PI/2,38)
    y=width*(.68+.28*np.sin(a))
    z=floor+width*.28*(1-np.cos(a))
    profile=list(zip(y,z))+[(y[-1],width*3)]
    pts=[(x,y,z) for y,z in profile for x in (-width*3,width*3)]
    q=[[i,i+1,i+3,i+2] for i in range(0,len(pts)-2,2)]
    m.add(g.mesh('Cyclorama',np.array(pts),np.array(q),smooth=True),'floor' if width==83 else 'graphite')

def orbit(cam,a,el,dist,z=0):
    d=np.array([math.sin(a)*math.cos(el),-math.cos(a)*math.cos(el),math.sin(el)])
    aim(cam,d*dist+[0,0,z],(0,0,z))

def build(plate,mode,anim,api):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    api=device()
    assert api=='CPU' or bpy.context.preferences.addons['cycles'].preferences.compute_device_type==api
    s=bpy.context.scene
    s.name=STEMS[plate]
    settings(s,mode,anim,api)
    compositor(s)
    mats=sh.library(plate==2,moving_pack=anim and plate==2)
    env=Model(mats,'00 / Laboratory')
    cam=camera(s)
    if plate==1:
        g.assembly(Model(mats,'01 / 480 stations • Level 10'),'g6')
        g.field(Model(mats,'02 / Biot–Savart • T'))
        g.stage(env)
        studio(env,-3.58,83)
        lighting(s)
        orbit(cam,.31,.385,94,-1.19)
    elif plate==2:
        p,d,up=g.macro(Model(mats,'01 / Station • illustrative hardware'))
        studio(env,-3.58,50)
        lighting(s,.107,p)
        aim(cam,p+d*6.4,p,up)
        cam.data.lens=55
        cam.data.dof.use_dof=True
        cam.data.dof.focus_distance=6.0
        cam.data.dof.aperture_fstop=1.25
        cam.data.dof.aperture_blades=9
        cam['focus']=p.tolist()
        cam['eye']=d.tolist()
        cam['up']=up.tolist()
    else:
        exhibits(s,cam,plate,mats,env)
    s['Source']='FluxLab / cache/summary_data.json'
    s['Virial stress']=1.0 if plate==3 else 0.0
    s.id_properties_ui('Virial stress').update(min=0.,max=1.,description='0 = materials, 1 = tension and compression')
    if not anim:
        for mat in mats.values():
            if (ctrl:=mat.node_tree.nodes.get('Virial_Stress_Mode')):
                drv=ctrl.outputs[0].driver_add('default_value').driver
                drv.type='AVERAGE'
                var=drv.variables.new()
                var.name='stress'
                var.targets[0].id_type='SCENE'
                var.targets[0].id=s
                var.targets[0].data_path='["Virial stress"]'

    s['Scope']='Magnet assembly only, zero auxiliary mass'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_distance=31
                space.overlay.show_overlays=False
                space.shading.color_type='MATERIAL'
                space.shading.show_cavity=True
    return s

def render(s,path):
    s.render.filepath=str(path)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print(f'RENDERED {path.name} in {time.monotonic()-start:.2f}s',flush=True)

def run():
    par=argparse.ArgumentParser()
    par.add_argument('--mode',choices=['preview','final'],default='preview')
    par.add_argument('--plate',type=int,nargs='+',default=list(range(1,7)))
    par.add_argument('--anim',action='store_true')
    par.add_argument('--uhd',action='store_true',help='4K for plates 1 and 2')
    par.add_argument('--frames',type=int,nargs='+')
    par.add_argument('--frame-dir',type=Path,help='Alternate output folder for animation tests')
    par.add_argument('--save-only',action='store_true')
    args=par.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    api=None
    for plate in args.plate:
        if args.anim and plate not in (1,2,6): continue
        s=build(plate,args.mode,args.anim,api)
        if args.anim:
            animate(s,plate,args)
            continue
        if args.mode=='final':
            if args.uhd and plate<=2: s.render.resolution_x,s.render.resolution_y=3840,2160
            bpy.context.preferences.filepaths.save_version=0
            s.render.filepath='//../renders/raw/'+STEMS[plate]+'.png'
            bpy.ops.wm.save_as_mainfile(filepath=str(BASE/'scenes'/(STEMS[plate]+'.blend')),compress=True)
        if not args.save_only:
            render(s,R/('raw' if args.mode=='final' else 'preview')/(STEMS[plate]+'.png'))

from exhibits import exhibits
from motion import animate
if __name__=='__main__': run()
