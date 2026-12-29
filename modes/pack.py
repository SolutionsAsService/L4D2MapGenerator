"""Pack a SHADW game mode as an addon VPK, for stock maps or for a freshly generated one.

  python3 modes/pack.py shadwlaststand                          # any stock map
  python3 modes/pack.py shadwconvoy --tiles corridor --seed 3   # also generates a map and its positions

With --tiles: writes build/<map>.vmf and <map>_nav.cfg, and the VPK carries the positions for <map>. Compile the VMF
(L4Dmcp l4d_compile_map) and build its nav mesh (l4d_nav_build) before playing it. A .bsp/.nav already in build/ is packed too.
"""
import argparse
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import vpk  # noqa: E402

MODES = ("shadwlaststand", "shadwconvoy", "shadwextraction", "shadwblackout")


def generate(tiles, seed, count, tries=50):
  import combiner
  folder = os.path.join(ROOT, "tiles", tiles) + "/"
  for attempt in range(tries):
    base, added, finale = combiner.generate(folder, seed + attempt, count)
    if finale and added == count:
      return base, seed + attempt
  raise SystemExit("no complete map in %d tries" % tries)


def main(argv):
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument("mode", choices=MODES)
  parser.add_argument("--tiles", help="tile set to generate a map from (corridor, sewer, hospital, street, office)")
  parser.add_argument("--seed", type=int, default=42)
  parser.add_argument("--tilecount", type=int, default=12)
  parser.add_argument("--map-name", help="default: <mode>_<tiles>_<seed>")
  parser.add_argument("--out", default=os.path.join(ROOT, "build"))
  args = parser.parse_args(argv)
  os.makedirs(args.out, exist_ok=True)

  with tempfile.TemporaryDirectory() as stage:
    shutil.copytree(os.path.join(HERE, args.mode), stage, dirs_exist_ok=True)
    scripts = os.path.join(stage, "scripts", "vscripts")
    shutil.copy(os.path.join(HERE, "shadw_core.nut"), scripts)
    name = args.mode
    if args.tiles:
      import ending
      import sites
      base, seed = generate(args.tiles, args.seed, args.tilecount)
      name = args.map_name or "%s_%s_%d" % (args.mode, args.tiles, seed)
      with open(os.path.join(args.out, name + ".vmf"), "w", newline="\n") as handle:
        handle.write(ending.vmf_text(base.map.root, name))
      with open(os.path.join(args.out, name + "_nav.cfg"), "w", newline="\n") as handle:
        handle.write(base.generateNavMeshScript())
      ending.write_script(args.out, name)
      ending.write_script(scripts, name)
      data = sites.build(base.map.root, base.joins)
      os.makedirs(os.path.join(scripts, "shadw_sites"))
      with open(os.path.join(scripts, "shadw_sites", name + ".nut"), "w", newline="\n") as handle:
        handle.write(sites.squirrel(data))
      for ext in (".bsp", ".nav"):
        if os.path.exists(os.path.join(args.out, name + ext)):
          os.makedirs(os.path.join(stage, "maps"), exist_ok=True)
          shutil.copy(os.path.join(args.out, name + ext), os.path.join(stage, "maps"))
      print("map %s: route %d units, %d spots, %d doorways" % (name, data["route_length"], len(data["spots"]), len(data["doors"])))
    target = os.path.join(args.out, name + ".vpk")
    print("packed %d file(s) into %s" % (vpk.write(stage, target), target))
  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
