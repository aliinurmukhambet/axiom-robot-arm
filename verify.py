"""Run inside Blender in background mode on a fresh copy of AXIOM.blend."""
import bpy
from pathlib import Path

root = Path(bpy.data.filepath).parent
script = bpy.data.texts['AXIOM_Live.py'].as_string()
assert script.strip() == (root / 'AXIOM_Live.py').read_text().strip()
assert len(bpy.data.scenes) == 1
assert not bpy.utils.blend_paths(), bpy.utils.blend_paths()
exec(compile(script, 'AXIOM_Live.py', 'exec'), {})
arm = bpy.app.driver_namespace['AXIOM_live']
assert arm['hand']['p'] is None
assert Path(arm['tick'].__globals__['handdir']) == root
arm['run']('SHIP')
for step in range(1800):
    arm['state']['last'] -= 1 / 60
    arm['tick']()
    if not arm['cell']['active']:
        break
assert len(arm['cell']['logs']) == 8, arm['cell']['logs']
assert not arm['cell']['held']
print('PASSED', arm['cell']['status'], arm['cell']['logs'])
arm['cleanup']()
