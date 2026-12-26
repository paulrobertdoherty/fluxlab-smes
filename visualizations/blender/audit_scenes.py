"""Load each saved scene without executing embedded code or rendering, verify SI attributes."""
from pathlib import Path
import json,bpy,numpy as np

base=Path(__file__).resolve().parent
ledger=json.loads((base/'cache/summary_data.json').read_bytes())['results']
scenes=sorted((base/'scenes').glob('0*.blend'))
assert len(scenes)==6
report={}
for file in scenes:
    bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    assert s.camera and s.render.engine=='CYCLES' and s.cycles.samples==192
    assert s.cycles.denoiser=='OPENIMAGEDENOISE' and s.view_settings.view_transform=='AgX'
    assert s.compositing_node_group and len(s.objects)<500
    assert all(not m.library for m in bpy.data.materials)
    assert all(im.packed_file or im.source in ('VIEWER','GENERATED') for im in bpy.data.images)
    info={'objects':len(s.objects),'samples':s.cycles.samples,'device':s.cycles.device,
          'dimensions':[s.render.resolution_x,s.render.resolution_y],'truss':{},'flux':[]}
    report[file.name]=info
    for o in s.objects:
        if o.type!='MESH': continue
        me=o.data
        if 'members' in o:
            attrs=me.attributes
            for k in ('stress_mpa','utilization','radius_m','length_m','is_primary','member_kg','member_id'):
                assert attrs[k].domain=='FACE' and attrs[k].data_type=='FLOAT'
                values=np.empty(len(me.polygons),dtype=np.float32)
                attrs[k].data.foreach_get('value',values)
                assert np.isfinite(values).all()
                if k=='utilization': assert values.min()>=0 and values.max()<1.0001
                if k=='radius_m': assert values.min()>=.001999
                if k=='member_id': assert len(np.unique(values))==o['members']
            assert me.uv_layers.active
            info['truss'][o.name]={'members':o['members'],'retained_kg':o['retained kg']}
        if (attr:=me.attributes.get('b_tesla')):
            b=np.empty(len(me.vertices),dtype=np.float32)
            attr.data.foreach_get('value',b)
            assert attr.domain=='POINT' and np.isfinite(b).all() and b.min()>0
            info['flux'].append([o.name,float(b.min()),float(b.max())])
    if file.name.startswith('01'):
        assert len(info['flux'])==18
        for strength in (1.,0.):
            s['Virial stress']=strength
            s.update_tag()
            bpy.context.view_layer.update()
            for mat in bpy.data.materials:
                if mat.node_tree and (ctrl:=mat.node_tree.nodes.get('Virial_Stress_Mode')):
                    assert abs(ctrl.outputs[0].default_value-strength)<.001
        g=ledger['g6']
        kept=sum(v['retained_kg'] for v in info['truss'].values())
        assert abs(kept+g['omitted_kg']-g['mass']['supports']-g['mass']['reinforcement'])<.01
    if file.name.startswith('05'):
        expected=sum(ledger[k]['mass']['supports']+ledger[k]['mass']['reinforcement']-ledger[k]['omitted_kg'] for k in ['g6','g61'])
        assert abs(sum(v['retained_kg'] for v in info['truss'].values())-expected)<.01
    print('Verified',file.name,info['objects'],'objects')
(base/'cache/scene_audit.json').write_text(json.dumps(report,indent=2))
