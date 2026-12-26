"""Cycles surface library. UV lengths are in metres. All texture inputs are procedural."""
import bpy


def node(tree,kind,**settings):
    n=tree.nodes.new(kind)
    for k,v in settings.items(): setattr(n,k,v)
    return n

def set_input(t,n,key,value):
    if isinstance(value,bpy.types.NodeSocket):
        t.links.new(value,n.inputs[key])
    else: n.inputs[key].default_value=value

def mathop(t,op,a,b=0):
    n=node(t,'ShaderNodeMath',operation=op)
    set_input(t,n,0,a)
    set_input(t,n,1,b)
    return n.outputs[0]

def blend(t,f,a,b,mode='MIX'):
    n=node(t,'ShaderNodeMixRGB',blend_type=mode)
    for i,v in enumerate((f,a,b)): set_input(t,n,i,v)
    return n.outputs[0]

def shader(t,kind,args):
    n=node(t,'ShaderNode'+kind)
    for k,v in args.items(): set_input(t,n,k,v)
    return n.outputs[0]

def noise(t,v,scale,detail=2):
    return shader(t,'TexNoise',{'Vector':v,'Scale':scale,'Detail':detail})

def stripe(t,u,v,a,b):
    phase=mathop(t,'ADD',mathop(t,'MULTIPLY',u,a),mathop(t,'MULTIPLY',v,b))
    return mathop(t,'ADD',mathop(t,'MULTIPLY',mathop(t,'SINE',phase),.5),.5)

def arrange(t):
    # Lay out the editable shader DAG in ranks, from coordinates to surface.
    ranks={}
    def walk(n,i):
        if ranks.get(n,-1)>=i: return
        ranks[n]=i
        for s in n.inputs:
            for l in s.links: walk(l.from_node,i+1)
    for n in t.nodes:
        if not any(s.is_linked for s in n.outputs): walk(n,0)
    y={}
    for n,i in ranks.items():
        n.location=(-250*i,y.get(i,0))
        y[i]=n.location.y-130-26*len(n.inputs)

def material(name,color):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    t=m.node_tree
    t.nodes.clear()
    return m,t,node(t,'ShaderNodeOutputMaterial')

def finish(m,t,out,surface):
    set_input(t,out,'Surface',surface)
    arrange(t)
    return m

def light(name,color,power):
    m,t,out=material(name,color)
    return finish(m,t,out,shader(t,'Emission',{'Color':(*color,1),'Strength':power}))

def stress(t,role,s):
    # Store both stress and derived design utilization on each polygon.
    u=node(t,'ShaderNodeAttribute',attribute_name='utilization').outputs['Fac']
    sigma=node(t,'ShaderNodeAttribute',attribute_name='stress_mpa').outputs['Fac']
    pos=mathop(t,'GREATER_THAN',sigma,0)
    cool=blend(t,u,(.004,.17,.21,1),(.015,.63,.55,1))
    warm=blend(t,u,(1,.39,.037,1),(1,.065,.018,1))
    color=blend(t,pos,warm,cool)
    weight=mathop(t,'ADD',.24,mathop(t,'MULTIPLY',u,.77))
    xray=shader(t,'BsdfPrincipled',{'Base Color':blend(t,.86,color,(.001,.002,.003,1)),'Metallic':.12,'Roughness':.4,'Specular IOR Level':.09,
                        'Emission Color':color,'Emission Strength':weight})
    if role in ('beam','winding'):
        xray=shader(t,'MixShader',{0:.78,1:shader(t,'BsdfPrincipled',{'Base Color':(.08,.065,.054,1),'Metallic':.81,'Roughness':.33}),2:shader(t,'BsdfTransparent',{})})
    control=node(t,'ShaderNodeValue',name='Virial_Stress_Mode',label='0  Surface    /    1  Virial')
    control.outputs[0].default_value=0
    return shader(t,'MixShader',{0:control.outputs[0],1:s,2:xray})

def surface(name,kind,color,metal,lo,hi,aniso=0,role=None,macro=False):
    m,t,out=material(name,color)
    tc=node(t,'ShaderNodeTexCoord')
    uv=tc.outputs['Object' if kind in ('floor','plinth') else 'UV']
    sep=node(t,'ShaderNodeSeparateXYZ')
    set_input(t,sep,0,uv)
    u,v=sep.outputs[0],sep.outputs[1]
    a=(*color,1)
    extra={}
    grain=noise(t,uv,550 if macro else 94)
    if kind=='satin_carbon':
        # The grazing camera sees individual fibers nearly edge-on. Preserve
        # the 2-by-2 twill in albedo without flipping the highlight direction
        # 90 degrees per tow or sending sharp steps to the bump input.
        diagonal=stripe(t,u,v,158,158)
        warp=stripe(t,u,v,316,0)
        weft=stripe(t,u,v,0,316)
        weave=blend(t,.32,diagonal,blend(t,diagonal,warp,weft))
        a=blend(t,weave,tuple(c*.44 for c in color)+(1,),(*color,1))
        micro=blend(t,.82,noise(t,uv,65,1),diagonal)
        extra={'Coat Weight':.20,'Coat Roughness':.24}
    elif kind in ('carbon','aramid'):
        freq=125 if macro else 28
        x,y=[mathop(t,'MULTIPLY',z,freq) for z in (u,v)]
        phase=mathop(t,'ADD',mathop(t,'FLOOR',x),mathop(t,'FLOOR',y))
        twill=mathop(t,'LESS_THAN',mathop(t,'FLOORED_MODULO',phase,4),2)
        tow=blend(t,twill,stripe(t,x,y,6.283,0),stripe(t,x,y,0,6.283))
        micro=blend(t,.82,grain,tow)
        a=blend(t,blend(t,.4,twill,tow),tuple(c*.52 for c in color)+(1,),a)
        extra={'Coat Weight':.45 if kind=='carbon' else .25,'Coat Roughness':.09,
               'Anisotropic Rotation':mathop(t,'MULTIPLY',twill,.25)}
    elif kind in ('titanium','plinth'):
        scale=node(t,'ShaderNodeVectorMath',operation='MULTIPLY')
        set_input(t,scale,0,uv)
        set_input(t,scale,1,(1,.023,.04))
        micro=blend(t,.72,grain,noise(t,scale.outputs[0],680 if macro else 130,2))
    elif kind in ('bronze','copper','tape'):
        grooves=stripe(t,u,v,1410 if macro else (320 if kind!='tape' else 1400),-265 if kind=='bronze' else 0)
        micro=blend(t,.87,grain,grooves)
        a=blend(t,micro,tuple(c*.64 for c in color)+(1,),a)
        if kind=='tape': extra['Specular Tint']=(.86,.94,1,1)
    elif kind=='epoxy':
        micro=grain
        extra={'Transmission Weight':.45,'IOR':1.54,'Subsurface Weight':.15,'Subsurface Scale':.004,'Coat Weight':.3}
    elif kind=='floor':
        coarse=noise(t,uv,.36,4)
        seam=mathop(t,'MAXIMUM',*[mathop(t,'LESS_THAN',mathop(t,'FLOORED_MODULO',z,5),.014) for z in (u,v)])
        micro=blend(t,.68,grain,coarse)
        a=blend(t,coarse,(.004,.008,.015,1),(.013,.019,.03,1))
        a=blend(t,seam,a,(.001,.002,.004,1))
        extra={"Specular IOR Level":.16}
    else: micro=grain
    rough=mathop(t,'ADD',lo,mathop(t,'MULTIPLY',micro,hi-lo))
    if kind not in ('floor','epoxy','graphite'):
        ao=node(t,'ShaderNodeAmbientOcclusion',samples=2)
        ao.inputs['Distance'].default_value=.045 if macro else .19
        a=blend(t,.44,a,ao.outputs[0],'MULTIPLY')
    bump=node(t,'ShaderNodeBump')
    bump.inputs['Strength'].default_value=.19 if macro else .12
    if kind=='satin_carbon':
        bump.inputs['Strength'].default_value=.06
    bump.inputs['Distance'].default_value=.00055 if macro else .0014
    set_input(t,bump,'Height',micro)
    if kind in ('titanium','carbon','satin_carbon','plinth','bronze','copper','tape','aramid'):
        bevel=node(t,'ShaderNodeBevel',samples=2)
        bevel.inputs['Radius'].default_value=.0009 if macro else .002
        set_input(t,bump,'Normal',bevel.outputs[0])
    args={'Base Color':a,'Metallic':metal,'Roughness':rough,'Normal':bump.outputs[0],
          'Anisotropic':aniso,**extra}
    if aniso and kind!='plinth':
        tan=node(t,'ShaderNodeTangent',direction_type='UV_MAP')
        args['Tangent']=tan.outputs[0]
    bsdf=shader(t,'BsdfPrincipled',args)
    return finish(m,t,out,stress(t,role,bsdf) if role else bsdf)

def flux():
    m,t,out=material('Magnetic_Flux',(.02,.75,1))
    b=node(t,'ShaderNodeAttribute',attribute_name='b_tesla').outputs['Fac']
    f=mathop(t,'DIVIDE',b,15.338455)
    ramp=node(t,'ShaderNodeValToRGB')
    set_input(t,ramp,0,f)
    cr=ramp.color_ramp
    cr.elements[0].color=(.007,.06,.62,1)
    cr.elements[1].color=(.75,1,1,1)
    cr.elements.new(.35).color=(.008,.52,1,1)
    cr.elements.new(.68).color=(.02,.92,1,1)
    pulse=node(t,'ShaderNodeValue',name='Flux_Pulse')
    pulse.outputs[0].default_value=1.
    e=shader(t,'Emission',{'Color':ramp.outputs[0],'Strength':mathop(t,'MULTIPLY',
            mathop(t,'ADD',2.05,mathop(t,'MULTIPLY',f,9.)),pulse.outputs[0])})
    edge=node(t,'ShaderNodeLayerWeight').outputs['Facing']
    return finish(m,t,out,shader(t,'MixShader',{0:mathop(t,'MULTIPLY',edge,.87),1:e,2:shader(t,'BsdfTransparent',{})}))

def volume():
    m,t,out=material('Bore • bounded haze',(.02,.23,.32))
    vol=shader(t,'VolumePrincipled',{'Density':.006,'Color':(.01,.33,.5,1),
                  'Emission Color':(.004,.55,.93,1),'Emission Strength':.023})
    set_input(t,out,'Volume',vol)
    arrange(t)
    return m

def library(macro=False,moving_pack=False):
    carbon=('carbon',(.023,.029,.038),.12,.22,.38,.78)
    ti=('titanium',(.57,.54,.50),1,.24,.37,.48)
    bronze=('bronze',(.76,.46,.23),1,.18,.30,.65)
    spec={
      'beam':('Carbon_Winding_Beams',*carbon,'beam'),'tie':('Carbon_Tension_Ties',*carbon,'tie'),
      'carbon':('Carbon_Bands',*carbon),'strut':('Titanium_Compression_Struts',*ti,'strut'),
      'titanium':('Titanium_Saddles',*ti),'core':('Bucking_Core',*ti),
      'nb3sn':('Nb3Sn_Cable',*bronze,'winding'),'bronze':('Bronze / strands',*bronze),
      'nbti':('NbTi_Winding','copper',(.85,.42,.24),1,.18,.29,.57),
      'rebco':('REBCO_Tape','tape',(.78,.77,.75),1,.19,.27,.5),
      'aramid':('Aramid_Band','aramid',(.68,.49,.14),.05,.35,.48,.44),
      'epoxy':('Epoxy_Matrix','epoxy',(.026,.21,.225),.04,.15,.17),
      'floor':('Metrology slate','floor',(.01,.016,.026),.08,.29,.52),
      'plinth':('Gunmetal / plinth','plinth',(.027,.043,.058),.84,.37,.49,.28),
      'graphite':('Graphite','graphite',(.026,.036,.055),.33,.35,.49),
      'stainless':('Stainless','titanium',(.48,.53,.59),1,.25,.34,.4)}
    if moving_pack:
        spec['top_panel']=('Carbon / satin top panel','satin_carbon',carbon[1],.12,.32,.39,.24)
    mats={k:surface(*args,macro=macro) for k,args in spec.items()}
    mats.update(ring=light('Etched datum',(.21,.52,.66),.56),ice=light('Flux datum',(.042,.79,1),3.4),
                white=light('Platinum inlay',(.66,.83,.91),1.5),flux=flux(),haze=volume())
    return mats

def mode(x):
    for m in bpy.data.materials:
        if m.node_tree and (v:=m.node_tree.nodes.get('Virial_Stress_Mode')):
            v.outputs[0].default_value=x
