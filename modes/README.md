# SHADW game modes

Four L4D2 mutations (Squirrel, Extended Mutation System): **Last Stand**, **Convoy**, **Extraction**, **Blackout**. Type `!help` in chat.
Their source is [shadw-modding](https://github.com/SolutionsAsService/shadw-modding); fix it there, then `python3 modes/vendor.py ../shadw-modding`.
Their logic passes scripted tests against a stand-in for the game API. **They have not been run in the game yet.**

```sh
python3 modes/pack.py shadwlaststand                          # build/shadwlaststand.vpk, for stock maps
python3 modes/pack.py shadwconvoy --tiles corridor --seed 3   # a new map, its positions and the VPK
```

Copy the VPK into `left4dead2/addons` and type `map c1m2_streets shadwlaststand` in the console. For a generated map, compile the `.vmf` and
build its nav mesh first ([L4Dmcp](https://github.com/SolutionsAsService/L4Dmcp): `l4d_compile_map`, `l4d_nav_build`, `l4d_install_addon`,
`l4d_run_map` with `mode`).

## What a generated map adds

| Mode | From the map's layout |
|---|---|
| Convoy | the truck drives the real start-to-finale route, checkpoints spaced along it |
| Last Stand | a barricade placed near a tile doorway closes that doorway |
| Extraction | the extraction point is the finale; objectives and caches sit at spread-out spots |
| Blackout | generators sit at spread-out spots |
