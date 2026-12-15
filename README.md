# FC Guria office – 3D model

Rhino 3D model of the F.C. Guria office (brick hall with arched windows, timber-beam and brick-vault ceiling, glossy wood floor, anthracite partitions), plus the scripts that generated the first version and preview renders.

![Overview](renders/00_overview.jpg)

## What's here

| Folder | Contents |
|---|---|
| `model/` | **Latest model**: `FC_Guria_Office.3dm` (Rhino 8, metres) with its textures. Includes the manual redline fixes from 15 Dec 2026 (walls, windows, hall ceiling rebuilt as solids). Keep the `.3dm` and the `.jpg` textures in the same folder. |
| `renders/` | Preview renders of the first generated version (overview, axo, 7 interior views). |
| `source/` | Python generator for the first version: `build_model.py` → `write_3dm.py` (rhino3dm), `textures.py`, `render.py` (Blender bpy), `annotate.py`. |
| `docs/` | Photo/video mapping notes and plan, plus Rhino viewport snapshots from the redline session. |

Layer list, materials and orientation are in [`model/README.txt`](model/README.txt).

## Working without a local setup

- **Look at it:** the renders and snapshots show in the browser right here on GitHub.
- **Change it with Claude:** ask Claude (claude.ai/code or a Claude project with this repo attached) to change the model. It can edit `source/build_model.py`, regenerate the `.3dm` and renders in the cloud, and commit the result here.
- **Live Rhino work:** download `model/` (Code → Download ZIP), open `FC_Guria_Office.3dm` in Rhino on any PC, then commit the saved file back (GitHub → Add file → Upload files).

> Note: `model/FC_Guria_Office.3dm` contains the hand-made redline fixes. Re-running `source/build_model.py` produces the *original* generated layout and would not include those fixes, so treat the `.3dm` as the master from now on.

## Rebuilding from source (optional)

```bash
pip install rhino3dm numpy mapbox-earcut pillow   # + bpy for render.py
mkdir -p build
python source/textures.py                                  # writes textures (edit OUT path at the top)
python source/build_model.py build                         # writes build/scene.pkl
python source/write_3dm.py build/scene.pkl build/FC_Guria_Office.3dm
```

## Open to-dos

- Lobby and south room ceilings
- Move the whiteboard
- Replace estimated dimensions (40 × 14 m) with real measurements
