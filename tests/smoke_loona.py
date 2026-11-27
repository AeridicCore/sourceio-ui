"""End-to-end smoke test on a copy of the ReVAmped Loona file.

Run on a *copy* of the .blend, never the original::

    blender -b COPY.blend --factory-startup --python-exit-code 1 \
        --python tests/smoke_loona.py -- SANDBOX OUT_DIR

Scans, builds, plans with SourceIO, then exports and compiles with the
built-in studiomdl into ``OUT_DIR`` and prints what happened.
"""

import re
import sys
import time
from pathlib import Path

args = sys.argv[sys.argv.index('--') + 1:]
sandbox, out = Path(args[0]).resolve(), Path(args[1]).resolve()
sys.path[:0] = [str(sandbox), str(Path(__file__).resolve().parents[2])]

import bpy  # noqa: E402
import SourceIO  # noqa: E402
import sourceio_character_builder as scb  # noqa: E402

SourceIO.register()
scb.register()

from SourceIO.blender_bindings.ui.export_nodes.build_graph import (  # noqa: E402
    compile_plan, export_plan, plan_model)
from sourceio_character_builder.build import OUTPUT_NODE_NAME, build_tree  # noqa: E402
from sourceio_character_builder.flex_plan import HLMV_FLEX_CONTROLLER_LIMIT, plan_flex  # noqa: E402
from sourceio_character_builder.scan import mesh_shapes, scan_scene  # noqa: E402

scene = bpy.context.scene
scan_scene(scene)
settings = scene.sio_character
settings.model_path = 'models/reVAmped_v5/reVAmped_Loona.mdl'
settings.material_dir = 'models/aeridiccore/loona_v5'
(out / 'game').mkdir(parents=True, exist_ok=True)
(out / 'game' / 'gameinfo.txt').write_text(
    '"GameInfo"\n{\n\tgame "smoke"\n\tFileSystem\n\t{\n\t\tSteamAppId 1840\n'
    '\t\tSearchPaths\n\t\t{\n\t\t\tGame |gameinfo_path|.\n\t\t}\n\t}\n}\n')
settings.content_root = str(out / 'content')
settings.game_root = str(out / 'game')
if len(args) > 2:  # optional: an external compiler command with {game} and {qc}
    settings.compiler = 'COMMAND'
    settings.compiler_command = args[2]
rows = {row.obj.name: row for row in settings.meshes}
# As in loona.qc: panties share the pants bodygroup, chipped ears share ears.
rows['ReVAmped_panties1'].switch_to = bpy.data.objects['ReVAmped_pants_loona']
rows['ReVAmped_ears_Loona_chipped'].switch_to = bpy.data.objects['ReVAmped_ears_Loona']

flex = plan_flex(mesh_shapes(settings.meshes))
print(f'SMOKE flex: {flex.slider_count} sliders, {flex.mdl_count} controllers, '
      f'{len(flex.rules)} rules, {len(flex.to_mute)} keys to mute')
# SFM's studiomdl crashes above 128 controllers: on this copy only, mute the
# last mono controllers' shape keys until the model fits.
for controller in [c for c in reversed(flex.controllers) if not c.stereo]:
    if flex.mdl_count <= HLMV_FLEX_CONTROLLER_LIMIT:
        break
    for row in settings.meshes:
        keys = row.obj.data.shape_keys
        if keys and controller.name in keys.key_blocks:
            keys.key_blocks[controller.name].mute = True
    print('SMOKE muted for the limit:', controller.name)
    flex = plan_flex(mesh_shapes(settings.meshes))
print(f'SMOKE flex after: {flex.mdl_count} controllers')
start = time.perf_counter()
tree = build_tree(scene)
print(f'SMOKE build: {time.perf_counter() - start:.1f} s, {len(tree.nodes)} nodes')
start = time.perf_counter()
plan = plan_model(tree.nodes[OUTPUT_NODE_NAME])
print(f'SMOKE plan: {time.perf_counter() - start:.1f} s')
for line in plan.qc_text.splitlines():
    if re.match(r'\s*(\$model|\$bodygroup|studio|blank|\$cdmaterials|\$modelname)', line):
        print('SMOKE qc:', line.strip())
start = time.perf_counter()
export_plan(plan)
log = compile_plan(plan)
print(f'SMOKE compile: {time.perf_counter() - start:.1f} s')
print('SMOKE log tail:', *log.splitlines()[-15:], sep='\n  ')
print('SMOKE mdl exists:', plan.model_file.exists(), plan.model_file)
