# Kyotram (Keifuku Randen Mobo 1) for Transport Fever 2

A model of the KYOTRAM, the purple single-car tram of the Keifuku Randen line in Kyoto, built in Blender for use as a Transport Fever 2 mod.

## Status

- [x] Dimensions and layout from blueprint and photos (`reference/`, `blender/layout.json`)
- [x] First Blender model (`blender/kyotram.blend`, previews in `previews/`)
- [x] Game-ready: LODs, textures, TF2 export
- [x] TF2 mod: single car and two-car set, 70 km/h, 19 passengers per car (`mod/kyotram_randen_1`)
- [ ] Tested in game

## Real vehicle data

| | |
|---|---|
| Overall length | 15,000 mm |
| Carbody length | 14,260 mm |
| Width | 2,640 mm max, 2,455 mm body |
| Roof height | 3,305 mm (3,845 mm with pantograph folded) |
| Floor height | 795 mm |
| Gauge | 1,435 mm |
| Real capacity | 77 (24 seated) |
| Real max speed | 40 km/h |

## In-game values

- Max speed 70 km/h (raised from the real 40 km/h, first to 50 and then to 70 to match vanilla modern trams so it is usable in other cities)
- Capacity 19 per car, following the ~1.25 passengers per metre ratio of vanilla TF2 trams
- Buy menu offers a single car or a coupled two-car set

## Rebuilding the model

The model is generated from a script, so changes go into `blender/build_kyotram.py` or `blender/layout.json`, not by hand in the .blend file.

```
blender --background --python blender/build_kyotram.py
blender --background --python blender/render_previews.py -- previews
```

## Building the TF2 mod

The game files are generated from the same model, so the mod can be rebuilt after any model change:

```
python blender/build_parts.py                        # model as separate parts -> kyotram_parts.blend
python blender/tf2_prepare.py kyotram_parts.blend game   # LOD0/1/2 meshes, exported as TF2 .msh/.msh.blob
python3 blender/tf2_textures.py game                  # colour atlas, metal/gloss, normal, emissive (.dds)
python3 blender/tf2_mod.py game mod/kyotram_randen_1   # .mdl (single + 2-car set), .mtl, mod.lua
python blender/tf2_verify.py game 0 renders threequarter  # reads the exported files back and renders them
```

| LOD | Distance | Triangles | Contents |
|---|---|---|---|
| 0 | 0-100 m | ~60k | full body, interior, glass, bogies, wheels |
| 1 | 100-400 m | ~15k | exterior only, dark opaque windows |
| 2 | 400-1600 m | ~4k | one simplified mesh |

Install: copy `mod/kyotram_randen_1` into the game's `mods` folder and enable it in the mod list.
