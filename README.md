## About
A random map generator for Source engine games, aimed at Left 4 Dead 2. It joins hand-made or generated map tiles into one level (`combiner.py`), checks the result (`validate_vmf.py`) and writes the nav mesh script. It is maintained as the map generator of the SHADW modding stack (`shadw-modding`, adapter `l4d2-hammer`).
Created by Mc$core (http://www.hehoe.de/mcs). CC BY-SA 3.0.

Doom levels also convert to Left 4 Dead 2 maps and campaigns: see [`doom/`](doom/README.md).

Generated maps can carry positions for four game modes (Last Stand, Convoy, Extraction, Blackout): see [`modes/`](modes/README.md).

## Endings and floor plan pictures

Every generated map ends: a radio at the finale starts waves and tanks, then an escape vehicle arrives (`ending.py`; `--no-ending` to skip).
Next to `out.vmf` you get `out_finale.nut`: put it in `left4dead2/scripts/vscripts/` (L4Dmcp's `l4d_compile_map` does this), and build the nav
mesh with FINALE areas marked (L4Dmcp's `l4d_nav_build` does). Not yet played in game in this form; the Doom campaigns use the same entities.

Any picture or web link can be a map:

```sh
python3 image2vmf.py https://example.com/picture.jpg mymap.vmf   # or a file: plan.png, photo.jpg
```

Floor plans and drawings keep their lines as walls; in photos the strong outlines become walls. Cut-off areas are joined by corridors, guns and
medkits are placed at the start and ammo on the way, and `mymap_preview.png` shows the layout. `--mode plan|photo`, `--invert` and `--max-size`
change the reading. A link to a web page works when the page has a preview image.

Brightness shapes the map: lighter floor is higher (16 unit steps, never more than one between neighbours), darker walls are taller and use
another material, and the lamps take the picture's colours. `--flat` turns this off.

## Testing on a PC with the game (for agents)

Everything here passes its checks without the game. **Nothing below has been run in Left 4 Dead 2 yet**: that is the job.

### Rules

- Never start a second copy of the game, and give every game session a time limit. Steam must be running.
- Test with `-insecure` on a LAN game only (the tools already do).
- Report what really happened. For each test give the furthest step reached: generated, compiled, nav built, loaded, hand-played. Quote errors.
- Write the results to `docs/test-results.md` (date, commit, step reached, errors) and commit it.

### Setup

Windows with Left 4 Dead 2 and **Left 4 Dead 2 Authoring Tools** (`steam://install/563`, same Steam library), Python 3.10 or newer.

```sh
git clone https://github.com/SolutionsAsService/L4D2MapGenerator
git clone https://github.com/SolutionsAsService/L4Dmcp
git clone https://github.com/SolutionsAsService/shadw-modding
pip install numpy pillow
cd L4D2MapGenerator
python test_endings.py && python test_modes.py      # must pass before touching the game
```

Register [L4Dmcp](https://github.com/SolutionsAsService/L4Dmcp) as an MCP server (its README, "Use it") and run `l4d_find_install`:
`found` and `tools_ready` must both be true. The tools below are its tools. Pass full paths.

### 1. A generated map (do this first)

| Step | Do | Passes when |
|---|---|---|
| Generate | `python combiner.py --tilesdir tiles/corridor --seed 4 --tilecount 8 --outfile build/t1.vmf --cfgfile build/t1_nav.cfg` (make `build/` first) | `t1.vmf`, `t1_finale.nut`, `t1_nav.cfg` exist |
| Check | `l4d_validate_vmf` | no problems |
| Compile | `l4d_compile_map` on `build/t1.vmf` | `ok`, no leak, `finale_script` reported |
| Nav | `l4d_nav_build` with `map_name` `t1`, `nav_cfg` `build/t1_nav.cfg` | `ok`, analysed, more than 50 areas, "finale area marked" |
| Load | `l4d_run_map` `t1`, then `l4d_read_console_log` | `loaded`, `survived`, no script errors |
| Play | console: `map t1` | survivors spawn, bots walk, infected chase, the radio is at the far end |
| Finale | console: `sv_cheats 1`, then `ent_fire shadw_finale ForceFinaleStart` | waves and Tanks, the vehicle appears, standing by it wins |

### 2. A picture map

Same steps, generated with `python image2vmf.py <picture or link> build/p1.vmf` and `map_name` `p1`. Try a floor plan first, then a photo.
Compare the map with `p1_preview.png`. A photo map has about 2,000 brushes: if the compile fails or takes too long, record the log, then
try `--max-size 96`, then `--flat`. Also check that the 16 unit floor steps are walkable for survivors, bots and infected.

### 3. The four game modes on stock maps

From `shadw-modding`, one at a time, `shadwlaststand` first:

```sh
python tools/shadw-mod playtest mods/shadwlaststand
```

It installs the mode, starts `c1m2_streets`, and after you quit prints the script errors (saved in `mods/<mode>/build/playtest.log`).
In chat: `!help`, `!start`. Check that waves stop between rounds, shop, barricades and traps work, and every Tank wave arrives.
Then `shadwconvoy`, `shadwextraction`, `shadwblackout`. What to verify is listed in shadw-modding's `docs/MUTATIONS.md`.
Fix mode code in shadw-modding, then `python modes/vendor.py ../shadw-modding` here.

### 4. A mode on a generated map

`python modes/pack.py shadwconvoy --tiles corridor --seed 3` writes `build/shadwconvoy_corridor_3.vmf` and `.vpk`. Compile and build nav as in
step 1 (the map name is the file name), `l4d_install_addon` the `.vpk`, then `l4d_run_map` with `mode` `shadwconvoy`.
The console must say `[SHADW] started, map positions: from generator`.

## Repository layout
| Path | What it is |
|---|---|
| `combiner.py` | Joins tiles into a map, writes `combined.vmf` and the nav script |
| `MapTile.py`, `VMFFile.py`, `VMFNode.py` | Tile, VMF file and VMF node classes |
| `make_tiles.py` | Writes the procedural tile sets into `tiles/` |
| `tiles/` | Tile sets: `office` (hand-made) and `corridor`, `sewer`, `hospital`, `street` (generated) |
| `validate_vmf.py` | Checks a map or a tile set (IDs, spawn, nav markers, `--reach` flood fill) |
| `selftest.py` | Rotation and translation self-test for a tile set |
| `modes/` | Four SHADW game modes and their packer ([README](modes/README.md)) |
| `sites.py`, `test_modes.py` | Route, spots and doorways of a generated map, for the modes |
| `docs/roadmap.md` | Where the generator can go next |
| `doom/` | Doom WAD to VMF converter, its tests and its [README](doom/README.md) |
| `docs/sources.md` | Outside map sources and floor plans, with licenses and plans |
| `.github/workflows/ci.yml` | Generates and validates every set on each push |

## Quick start (any machine with Python 3 and NumPy)
```
python3 make_tiles.py                                    # once: writes tiles/corridor, sewer, hospital, street
python3 combiner.py --tilesdir tiles/corridor --tilecount 12 --seed 42 --outfile corridor.vmf
python3 validate_vmf.py corridor.vmf --reach             # expect: 0 errors
```
`combiner.py` writes the nav script `<outfile>.cfg` next to the VMF when the game's `cfg` folder is not at `../../../left4dead2/cfg`.

## Usage:
* Put the files into the directory `…\Steam\SteamApps\common\left 4 dead 2\sdk_content\mapsrc\mcs`.
* Hold shift while performing a right-click in the directory and open a PowerShell or command-line here.
* Run the python script `combiner.py`. It writes `combined.vmf`. Tested with Python 3.7 to 3.13 and NumPy 1.17 to 2.5.
* Open the resulting map source file `combined.vmf` in the Hammer Editor with the appropriate configuration (for L4D2 Hammer is started from the L4D2 Authoring Tools).
* Choose File → Run Map.
* Start L4D2 with the console enabled (using `-console` and `-dev` as command-line parameters is recommended) and load the map (direct execution by Hammer is fine, too).
* Execute the config file `combined.cfg` by entering `exec combined` in the console.
* Press the + key on your keypad repeatedly. This will let the game generate the nav mesh. Keep striking it until the level loads for the second time and cheats are disabled again. Continuing to strike + will do nothing but printing "Finished" to the console.
* Restart L4D2 and start playing!

## Advanced Usage:
* Use `--seed N` and `--tilecount N` for different maps. The generator tries `--tries` consecutive seeds (default 50) until one yields all tiles *and* the finale, and never writes an incomplete map.
* Run `python3 validate_vmf.py combined.vmf --tiles tiles/office/` to check the result (duplicate IDs, spawn point, nav markers) and the tile set.
* In case the final map cannot be added, try a different setting or tweak the map in Hammer.
* Create additional tiles or new tile sets (see below)

## Changes since the original release
- Finale is guaranteed: the old single-shot run lost the finale for 5 of 8 test seeds and wrote a map that could not be finished. Now a seed is retried until the map is complete.
- `info_player_start` is added on the first `info_survivor_position`: the combiner stripped every one from appended tiles and the start tile had none, so the output had no spawn entity.
- `DeleteRecurse` no longer skips the sibling after a deleted node (this was the `TODO: sometimes not all remaining doors are removed`).
- `sides` lists of overlays keep their separating spaces when IDs are shifted (they were glued into one number).
- `once_` tiles are removed from the pool in every weighted copy; `--seed`/`--tilecount` are integers; deprecated `numpy.fromstring` text mode replaced; files use LF.
- `validate_vmf.py` and a GitHub Action generate ten seeds and validate each.

## Tile rotation and tile sets
- Every tile is also used turned by 90, 180 and 270 degrees (`--no-rotate` turns it off). Rotation moves planes, origins, `angles`, texture axes, displacement vectors, overlay basis vectors and door hinge `axis`; `selftest.py` checks that four turns are the identity and that rotating twice by 90 equals 180.
- Translation now also moves displacement `startposition` and door hinge `axis`, which it previously left behind.
- New procedural sets from `make_tiles.py`: `corridor`, `sewer`, `hospital`, `street` (11 tiles each: start, finale, straights, corner, tee, cross, dead end, pillar hall, rooms). Use `--tilesdir tiles/sewer`. They are plain dev-texture boxes to dress in Hammer; regenerate with `python3 make_tiles.py`.
- `python3 validate_vmf.py map.vmf --reach` flood fills the free space from the start to the finale marker and reports leaks. Exact for the procedural sets; coarse for the office set (sloped brushes), where problems are only warnings.

## Included Features:
- Nonlinear levels
- Support for more than one door per direction
- Support for doors in arbitrary position
- Support for overlays and cubemaps
- Checks for different door sizes
- Loop detection and mending with self
- Support for rectangular shaped map tiles of arbitrary size
- Improved map tile collision detection
- Support for more than one ground level

## Missing Features:
- proper translation of materials
- fully automated nav mesh generation ("pointer" crosshair is not updated with setpos - player interaction needed)
- to be checked: what else apart from overlays and cubemaps needs IDs to operate
- to be checked: alpha blending on displacements
- Improved layout generation
- Calculate distances while generating (Dijkstra?), limit dead-end lengths
- Support ladders
- Improve automatic navigation mesh generation

## Map Tiles:
A map tile is connected to the next tile with a "portal". To define a portal, create a solid brush within the outmost side of the tile. Apply the material `DEV/DEV_BLENDMEASURE` (configurable) to the side facing outward only. This markes this exact position to be a "portal". The combiner looks for portals to mend the tiles together. You may place a `prop_door_rotating` in the vicinity (configurable) of the portal. In case the door leads to nowhere, the combiner will remove the door and leaves the solid in place. In case the door connects to another room, the solid is removed and the door is left in place. A map tile must allow player transit between all portals.  
A tile is always translated only, never rotated. Due to the translation, all positions will become integers (they should be integers anyway). Angles are unaffected.

## Test results

**Generator, run in CI on every push** (Python 3.12, NumPy):
- Rotation and translation self-test passes for all five sets: four quarter turns return the original and two 90 degree turns equal 180.
- Every tile of every set is well formed, and the generated sets match `make_tiles.py` output.
- 40 maps (4 generated sets x 10 seeds, 12 tiles each) have unique IDs, a spawn point, a reachable finale and no leaks.
- The office set still generates; its reachability check is coarse because of its sloped brushes, so problems there are warnings.

**Compiled and played** on Left 4 Dead 2 with the Authoring Tools (app 563):
- `corridor`, 12 tiles plus finale, seed 42, 232 KB VMF: `vbsp` exit 0, no leak, 39 s; `vvis` and `vrad` exit 0. One warning: two sides still use `DEV/DEV_BLENDMEASURE`, the portal marker. The map loads as `gen_corridor`, you spawn in the start tile and can walk all of it. The tiles are plain white dev textures.
- The other sets (`sewer`, `hospital`, `street`, `office`) are checked offline only. They have not been through `vbsp` or played.

**Not done:** the finale tile has nav markers and a spawn but no rescue vehicle or `trigger_finale`; nav mesh generation still needs the in-game `exec` step (or [L4Dmcp](https://github.com/SolutionsAsService/L4Dmcp) to drive it unattended); the dev materials are not themed.

## Doom
The Doom converter lives in [`doom/`](doom/README.md): 68 of 68 Freedoom levels compile and have a nav mesh, and three Freedoom campaigns of five maps each play through unattended with a ramping Director and a finale.
