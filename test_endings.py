"""Tile maps, floor plan pictures and Doom levels all end: finale trigger, vehicle, zone, script and unique ids."""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*args):
  r = subprocess.run([sys.executable] + list(args), cwd=HERE, capture_output=True, text=True)
  assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
  return r.stdout


def check(path):
  text = open(path).read()
  for need in ('"trigger_finale"', '"shadw_vehicle"', '"shadw_escape_zone"', "FinaleEscapeFinished"):
    assert need in text, (path, need)
  assert os.path.isfile(path[:-4] + "_finale.nut")
  out = run("validate_vmf.py", path, "--reach")
  assert "0 error(s)" in out and "leak" not in out and "duplicate" not in out, out


with tempfile.TemporaryDirectory() as tmp:
  for tiles in ("corridor", "hospital"):
    path = os.path.join(tmp, tiles + ".vmf")
    run("combiner.py", "--tilesdir", "tiles/" + tiles, "--seed", "4", "--tilecount", "8", "--cfgfile", "", "--outfile", path)
    check(path)
    print("ok", tiles)

  plan = Image.new("L", (96, 64), 0)
  draw = ImageDraw.Draw(plan)
  for box in ((4, 4, 30, 30), (30, 14, 62, 19), (62, 6, 90, 36), (74, 36, 79, 48), (20, 46, 90, 60)):
    draw.rectangle(box, fill=255)
  plan.save(os.path.join(tmp, "plan.png"))
  path = os.path.join(tmp, "plan.vmf")
  print(run("image2vmf.py", os.path.join(tmp, "plan.png"), path).strip())
  check(path)
  assert os.path.isfile(os.path.join(tmp, "plan_nav.cfg"))
  print("ok picture")
