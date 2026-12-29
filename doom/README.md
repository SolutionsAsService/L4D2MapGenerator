# Doom levels in Left 4 Dead 2

`doom2vmf.py` converts a vanilla Doom, Doom II or Freedoom level into a `.vmf` you can compile for Left 4 Dead 2. This folder holds the converter and its tests; the tile generator in the repo root does not depend on it.

```
python doom/doom2vmf.py freedoom/levels/e1m1.wad e1m1.vmf --level E1M1
python doom/doom2vmf.py freedoom/levels/map10.wad map10.vmf --sky      # big levels: open air, no ceilings
python doom/test_doom2vmf.py                                           # the converter's tests
```

## What it converts

| Doom | Left 4 Dead 2 |
|---|---|
| Floors and ceilings (BSP subsectors) | Floor and ceiling slabs, merged where they share a height |
| One-sided linedefs | Wall slabs |
| Player starts 1 to 4 | `info_player_start` and four `info_survivor_position` |
| Deathmatch starts | Extra survivor positions |
| Weapons, medkits, pickups | Item spawns |
| Weak monsters | `infected`; big ones become director-spawned specials and tanks |
| Sector light levels | One `light` per sector, dimmed with distance (`--brightness` scales all of them) |
| Flats and wall textures | Retail concrete, metal and brick materials; one Doom texture always maps to the same material |
| Doors and lifts | Not simulated: a closed door is an open doorway |
| 24-unit steps | Scaled to 18 so survivors can climb them; ledges they cannot jump get crate stairs |

Every room gets at least 112 units of headroom. Horizontal scale is 1.5, vertical 0.75.

Options: `--theme concrete|dev`, `--scale`, `--vscale`, `--headroom`, `--brightness`, `--sky`, `--merge-tol`, `--min-area`, `--nav-cfg`, `--nav-seeds`, `--no-climb-help`, `--no-enemies`, `--no-merge`, `--no-detail`, `--no-chain`, `--campaign-json`.

`vbsp` stops at about 65,000 t-junction indices. Large levels with ceilings can hit that; use `--sky` for those (open air, a dim sun instead of ceilings).

## Measured on all 68 Freedoom levels

Compiled with the L4D2 Authoring Tools (app 563, `vbsp`, `vvis`, `vrad`) and given a nav mesh by [L4Dmcp](https://github.com/SolutionsAsService/L4Dmcp)'s unattended driver.

| Result | Value |
|---|---|
| Levels compiled, no leak, no compile error | 68 of 68 |
| Compiled indoors, with ceilings | 55 |
| Needed open air (`--sky`) | 11 |
| Needed open air and simplified geometry | 2 |
| Levels with an analysed nav mesh | 68 of 68 |
| Nav areas per level | 147 (smallest) to 4,842 (largest) |

Example, E1M1 at scale 1.5: 182 sectors, 682 leaf polygons, 1,163 floor and ceiling slabs, 474 wall slabs, 480 brushes, 203 lights, 8 item spawns, 51 crate stair pieces, 29 infected. It compiled indoors, and its nav mesh has 2,480 areas.

Loaded in game as `map doom/e1m1`. Checked: it loads, survivors spawn on the four ordered positions, bots walk the mesh, the lighting is playable after the brightness fix. Not checked: infected chasing a human player on these meshes, and walking every crate stair.

A level converted on its own ends too: a radio finale and escape vehicle at the Doom exit, with `<map>_finale.nut` beside the VMF (`--no-finale` to skip).

## Nav mesh

`--nav-cfg` writes an in-game script that needs numpad `+` presses. To build the mesh with no key presses, use L4Dmcp: `python -m l4dmcp.nav <map>` (or its `l4d_nav_build` tool) launches the game, reads the `setpos` seeds from `<map>_nav.cfg`, runs `nav_generate_incremental` and `nav_analyze` and saves the `.nav`. Close any open copy of the game first, because only one can run.

## Doom levels as a campaign

`--campaign-json <file>` makes a level one map of a campaign. The JSON has `index`, `total`, `finale`, `next_map`, `lm_in`, `lm_out` and `ramp`.

- **Middle maps:** the level's Doom exit (a switch or a walk-over line, else the room farthest from the start) becomes an `info_changelevel` into the next map, with a landmark and a checkpoint door, plus an exit trigger that also calls the script level change.
- **Last map:** the exit becomes a `trigger_finale` radio, an escape vehicle and an escape zone.
- **Every map:** supplies near the start and a `logic_script` named `doom_ramp` that sets the Director for that map and carries health and gear to the next one.

L4Dmcp builds a whole campaign in one call: `python -m l4dmcp.campaign ep1 <freedoom/levels> --out <dir>`, or its `l4d_doom_campaign` tool. It compiles every map, builds the nav meshes, tags the finale area (the Director will not start a finale without one), and writes the mission file, the Director scripts and a Campaign menu card.

Three campaigns ship from Freedoom: `ep1` Knee-Deep in the Dead (E1M1, E1M2, E1M3, E1M4, E1M8), `ep2` The Shores of Hell (E2M1 to E2M4, E2M8), `ep3` Inferno (E3M1 to E3M4, E3M8).

### Measured: unattended playthroughs

`python -m l4dmcp.campaign <ep> <levels> --out <dir> --verify` plays a campaign through with four bots, with no human.

| Campaign | Level changes | Ramp applied on every map | Finale started | Finale peak infected |
|---|---|---|---|---|
| ep1 | 4 of 4 | yes | yes | 29 |
| ep2 | 4 of 4 | yes | yes | 37 |
| ep3 | 4 of 4 | yes | yes | 14 (first sample; not re-run for the peak) |

- **Ramp:** the common-infected cap climbs map by map, for example 14 on map 1 and 18 on map 2, up to 32 at the finale.
- **Finale:** waves, specials, tanks, the escape and the win all ran on `ep1_e1m8`. It was started with a test command, not by a player using the radio.
- **Carry-over:** health and gear were saved and restored for all 4 survivors on all 4 changes (ep2).
- **Not tested:** a human playing a campaign through the menu, and the menu card (never seen on screen).
