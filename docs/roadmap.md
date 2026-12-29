# Where the generator can go

It already knows what a hand-made map hides from a script: where the tiles, doorways and walkable ground are. Ideas in order of value for effort.

| # | Step | Gives | Needs |
|---|---|---|---|
| 1 | Compile and play one generated map with each mode | proof; every later step depends on it | an L4D2 install |
| 2 | A `holdout` layout: one defensible room, a set number of doors and windows | a real Last Stand arena | a new tile set and a branching layout rule |
| 3 | Vehicle tile set: wide roads, gentle turns, no doorframes | a convoy that does not clip walls | tiles, and a minimum-width check in `sites.py` |
| 4 | Endings: emit a finale trigger or a changelevel | L4Dmcp's validator stops warning that the campaign cannot end | the finale tile |
| 5 | Campaigns: several maps with a shared seed and level changes | Convoy and Extraction across chapters | reuse `doom/`'s campaign code |
| 6 | Blackout variants: per-tile lights with names, so a script can switch them | real darkness instead of fog | named lights in `make_tiles.py` |
| 7 | Loops and branches instead of one chain | side routes for optional objectives | `combiner.py` changes; route search already copes |
| 8 | Positions from Doom maps | the four modes on converted Doom levels | run `sites.build` on `doom2vmf` output (sloped brushes make it coarse) |

Other games: the tile joiner is VMF-specific, but the layout-to-positions idea carries to any game whose maps we generate.
