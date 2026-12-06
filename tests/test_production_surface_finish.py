"""Check pixel ownership, packing and interchange in the installed UV finishing route."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest


SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'refas'
BLENDER = os.environ.get('BLENDER_EXE') or shutil.which('blender')


@unittest.skipUnless(os.environ.get('REFAS_BLENDER_TESTS') == '1' and BLENDER, 'opt-in Blender')
class SurfaceFinishTests(unittest.TestCase):
    def test_guide_reopens_and_exports_its_painted_texture_without_extra_geometry(self):
        page = (SKILL/'references/production-surfaces.md').read_text().split('## Paint a surface finish on the host', 1)[1]
        recipe = page.split('```python\n', 1)[1].split('\n```', 1)[0]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skill = root/'refas'
            shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            script = root/'test.py'
            pre = """
            import bpy, sys, numpy as np
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.mesh.primitive_plane_add()
            plane = bpy.context.object
            image = bpy.data.images.new('Coating', width=64, height=64, alpha=True)
            image.alpha_mode = 'STRAIGHT'
            values = np.tile(np.array([.05,.08,.10,.75], dtype=np.float32), 64*64)
            image.pixels.foreach_set(values)
            image.update()
            def snapshot(im):
                data = np.empty(4*64*64, dtype=np.float32)
                im.pixels.foreach_get(data)
                return data.reshape(64,64,4)
            original = snapshot(image)
            mat = bpy.data.materials.new('Finish')
            mat.use_nodes = True
            tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
            tex.image = image
            shader = mat.node_tree.nodes.get('Principled BSDF')
            mat.node_tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
            plane.data.materials.append(mat)
            """
            post = """
            painted = snapshot(image)
            assert np.array_equal(painted[:,:,3], original[:,:,3])
            delta = np.any(painted != original, axis=2)
            assert 2 < delta.sum() < 30 and np.array_equal(painted[:20], original[:20])
            assert np.all(painted[delta][:,0] > original[delta][:,0])
            from surface_finish import paint_uv_polygons
            square=((0,0),(.25,0),(.25,.25),(0,.25))
            try:
                paint_uv_polygons(image, [(square,(1,0,0,1)), ([(2,0),(.2,0),(.25,.25)],(1,0,0,1))])
            except ValueError:
                pass
            else:
                raise AssertionError('bad UV accepted')
            assert np.array_equal(snapshot(image),painted)
            paint_uv_polygons(image, [(square,(1,0,0,1)), (square[::-1],(0,1,0,.5))])
            pix=snapshot(image)
            assert np.max(np.abs(pix[3,3,:3] - (.5,.5,0))) < .006
            assert np.array_equal(pix[:,:,3],original[:,:,3])
            assert np.array_equal(pix[17:,:,:],painted[17:,:,:])
            image.pack()
            bpy.ops.wm.save_as_mainfile(filepath='paint.blend')
            bpy.ops.wm.open_mainfile(filepath='paint.blend',load_ui=False,use_scripts=False)
            reopened = bpy.data.images['Coating']
            assert reopened.packed_file and np.max(np.abs(snapshot(reopened)-pix)) < .008
            bpy.ops.export_scene.gltf(filepath='paint.glb',export_format='GLB')
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath='paint.glb',disable_bone_shape=True)
            objects=[ob for ob in bpy.context.scene.objects if ob.type=='MESH']
            assert len(objects)==1 and len(objects[0].data.polygons)==2
            imported=next(n.image for n in objects[0].data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE')
            assert imported.packed_file and np.max(np.abs(snapshot(imported)[3,3,:3]-(.5,.5,0))) < .012
            """
            script.write_text("import sys\nsys.path.insert(0, "+repr(str(skill/'scripts/production'))+")\n"
                              +textwrap.dedent(pre)+recipe+'\n'+textwrap.dedent(post))
            cmd=[BLENDER,'-b','-t','2','--python-exit-code','1','-P',str(script)]
            run=subprocess.run(cmd,cwd=root,capture_output=True,text=True,timeout=90)
            self.assertEqual(run.returncode,0,run.stdout[-3500:]+run.stderr[-1800:])
