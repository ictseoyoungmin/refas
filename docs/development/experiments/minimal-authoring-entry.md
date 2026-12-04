---
name: refas
description: Build and revise reference-driven 3D assets with Blender, preserve editable source and useful renders, and resume local changes from saved project revisions. Use for modeling from images and improving an existing asset.
---

# RefAs — Reference Asset Foundry

Use Blender to create and edit the requested asset. Keep the original reference,
editable native scene and exact edit scripts. Choose the modeling technique.

## Run and continue

Paths below are relative to this skill root. Keep the project outside the skill.

```bash
python3 scripts/produce.py doctor
python3 scripts/produce.py init --root PROJECT --name asset-name --reference ORIGINAL_IMAGE
python3 scripts/produce.py status --root PROJECT
python3 scripts/produce.py run --root PROJECT --script EDIT.py --intent "describe this edit" --views ''
```

Write ordinary Blender Python with bpy. The first run starts from an empty scene,
including no World datablock; create scene resources as needed. A later run opens
the current saved native before executing the script. Importable optional helpers
and REFAS_OUTPUT_DIR are available in the worker. Use --input-blend or --input-glb
only when deliberately choosing a different input. Use ordinary native objects
and meaningful names. Keep required materials, UVs, rig data and object identity
when editing existing work.

`run` saves a new native revision. Use `restore --root PROJECT --revision ID` to
resume an earlier revision. Never overwrite the recorded revisions manually.
Use `inspect` for a specific object question and `verify` for saved-artifact
integrity. A successful command does not judge visual quality.

## Views and optional operations

`run --views hero,side` produces previews; --views '' skips them. Built-in views
reframe to current bounds. Use a fixed review specification for matched views;
read references/production-review.md for that format. Follow the task's supplied
view procedure when one is specified.

```bash
python3 scripts/produce.py authoring-capabilities --query "your operation"
```

The catalogue provides callable signatures and guide sections. Plain bpy and all
helpers are available. Read relevant API guidance as needed:

| Need | Guide |
| --- | --- |
| Mesh form, cuts, sculpting, reference coordinates | references/production-form.md |
| Sections, patches, panel interfaces and attachments | references/production-assemblies.md |
| Garment construction | references/production-garments.md |
| Cameras and review views | references/production-review.md |
| Topology, optimization and output | references/production-topology.md |
| Inputs, preservation, recovery and execution | references/production-project.md |

## Deliver

`deliver --root PROJECT` exports the saved native without rerunning its edit
script. `run --outputs delivery` combines an edit and export. Check the project
and topology guides for supported scene data and conversions. Deliver the selected
native and GLB, useful images and necessary source resources. Describe actual
reference fit and remaining limitations accurately.
