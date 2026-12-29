"""Every generated tile set yields positions on walkable ground, and a mode packs with them."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "modes"))
import pack  # noqa: E402
import sites  # noqa: E402
import vpk  # noqa: E402

for tiles in ("corridor", "sewer", "hospital", "street"):
  for seed in (1, 2, 3):
    base, _ = pack.generate(tiles, seed, 8)
    data = sites.build(base.map.root, base.joins)
    grid = sites.Grid(base.map.root)
    assert len(data["route"]) > 3 and data["route_length"] > 1000, (tiles, seed, data["route_length"])
    assert len(data["spots"]) == 6 and len(data["doors"]) == 9, (tiles, seed, len(data["doors"]))
    for p in data["route"] + data["spots"]:
      cell = tuple(int((p[i] - grid.low[i]) // sites.VOXEL) for i in range(3))
      assert not grid.solid[cell], (tiles, seed, p)
  print("ok", tiles)

with tempfile.TemporaryDirectory() as out:
  r = subprocess.run([sys.executable, os.path.join(HERE, "modes", "pack.py"), "shadwconvoy", "--tiles", "corridor", "--seed", "3", "--out", out],
                     capture_output=True, text=True)
  assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
  name = [f for f in os.listdir(out) if f.endswith(".vpk")][0]
  files = vpk.read(os.path.join(out, name))
  assert "scripts/vscripts/shadw_core.nut" in files and "modes/shadwconvoy.txt" in files
  assert b"SITES <- {" in files["scripts/vscripts/shadw_sites/%s.nut" % name[:-4]]
  print("ok pack", name)
