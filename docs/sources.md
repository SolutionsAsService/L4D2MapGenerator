# Outside sources for map layouts

We want more input than five hand-made tile sets: real level layouts from other games and real floor plans, turned into L4D2 geometry. This file records what we found, what its license allows, and where we keep it. **None of these sources has been converted yet.** `image2vmf.py` turns a plain black-and-white floor plan picture into a map.

The raw downloads live outside this repo, in `H:\L4D2-sources` (they are large and some are not ours to redistribute). Only converters, notes and small derived tiles belong in the repo.

## Downloaded

| Source | What it is | License | Plan |
|---|---|---|---|
| [4LT/map2vmf](https://github.com/4LT/map2vmf) | Converts Quake `.map` sources to Source `.vmf` (C, needs flex and bison) | zlib | Turns any Quake-family map source into a VMF we can cut into tiles |
| [Sch1nken/Valetudo-To-VMF](https://github.com/Sch1nken/Valetudo-To-VMF) | Robot-vacuum floor maps to VMF, with polygon tracing (earcut, simplify, imagetracer) | BSD-2-Clause | Reference for tracing a **blueprint image** into brushes |
| [m-agour/ResPlan](https://github.com/m-agour/ResPlan) | 17,000 residential floor plans as vector geometry | Data CC BY 4.0, code MIT | Room and wall polygons: layouts for hospital, office and house sets. Credit the authors |
| [MLSTRUCT/MLStructFP](https://github.com/MLSTRUCT/MLStructFP) | Multi-unit floor plan dataset | MIT | More plans, with structure labels |
| [freedoom/freedoom](https://github.com/freedoom/freedoom) | Free Doom levels as WAD sources | modified BSD | 2D sector maps extrude naturally into brushes |
| [xonotic/xonotic-maps.pk3dir](https://github.com/xonotic/xonotic-maps.pk3dir) | Xonotic arena map sources (Quake 3 `.map`) | GPL, per map, check each | Arena layouts; run through map2vmf after a Q3-to-Q1 brush clean-up |

## Found but not downloaded

- [CubiCasa/CubiCasa5k](https://github.com/CubiCasa/CubiCasa5k): 5,000 annotated plans, but the data is **CC BY-NC**, so no commercial use. The data is hosted outside the repo. Skip unless this stays a non-commercial hobby project.
- [Dylancyclone/VMF2OBJ](https://github.com/Dylancyclone/VMF2OBJ) (MIT) and [lasa01/plumber_core](https://github.com/lasa01/plumber_core) (Apache-2.0): VMF to mesh converters. Useful to preview generated maps outside Hammer.
- Quake community maps are mostly on Quake file archives, not GitHub, and carry per-author terms. Check each license before use.

## Pipeline ideas, cheapest first

1. **Doom sectors to brushes.** Read a WAD's vertices, linedefs and sectors, extrude each sector between its floor and ceiling heights, and add doors for door-tagged linedefs. This gives layouts that are known to play well.
2. **Floor plan polygons to tiles.** ResPlan gives room and wall polygons. Scale to Hammer units (1 unit is about 1.9 cm, so a 3 m corridor is about 160 units), extrude walls, place doors where rooms meet, and cut the result into tiles the combiner can join.
3. **Blueprint images.** Trace a scanned plan to polygons with the Valetudo-To-VMF approach (threshold, trace, simplify, triangulate or split into convex pieces), then follow step 2.
4. **Quake and Xonotic via map2vmf.** Convert, then cut into tiles with portals.

Every converter must pass the same gates as the procedural tiles: unique ids, a spawn, a reachable finale, no leaks (`validate_vmf.py --reach`), then `vbsp`, `vvis` and `vrad` through [L4Dmcp](https://github.com/SolutionsAsService/L4Dmcp).

## Known limits to design around

- L4D2 needs a nav mesh and Director data, not just walls. See the L4Dmcp `docs/learnings.md`.
- Dev textures render as flat white tiles. A theme step that swaps in retail materials is needed before maps look like a campaign.
- The finale needs `trigger_finale`, a rescue vehicle and FINALE nav areas. `ending.py` adds the first two; L4Dmcp marks the areas.
