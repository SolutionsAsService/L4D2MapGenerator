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

  # any picture at all: blank, solid black, noise, a smooth gradient, tiny, and one fetched from a link
  import functools
  import http.server
  import threading
  import numpy
  rng = numpy.random.default_rng(1)
  ramp = numpy.tile(numpy.linspace(0, 255, 200, dtype=numpy.uint8), (120, 1))
  pictures = {"white": Image.new("L", (300, 200), 255), "black": Image.new("L", (300, 200), 0), "tiny": Image.new("L", (3, 3), 128),
              "noise": Image.fromarray(rng.integers(0, 256, (240, 320), dtype=numpy.uint8)), "gradient": Image.fromarray(ramp)}
  for name, picture in pictures.items():
    picture.save(os.path.join(tmp, name + ".png"))
    out = os.path.join(tmp, name + ".vmf")
    run("image2vmf.py", os.path.join(tmp, name + ".png"), out, "--max-size", "80")
    check(out)
    assert os.path.isfile(os.path.join(tmp, name + "_preview.png"))
    print("ok any picture:", name)

  with open(os.path.join(tmp, "page.html"), "w") as handle:
    handle.write('<html><head><meta property="og:image" content="plan.png"></head></html>')
  handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
  handler.log_message = lambda *a: None
  server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
  threading.Thread(target=server.serve_forever, daemon=True).start()
  for page in ("plan.png", "page.html"):
    out = os.path.join(tmp, "link.vmf")
    os.environ["NO_PROXY"] = "127.0.0.1"
    run("image2vmf.py", "http://127.0.0.1:%d/%s" % (server.server_port, page), out)
    check(out)
  server.shutdown()
  r = subprocess.run([sys.executable, "image2vmf.py", "file:///etc/hostname", os.path.join(tmp, "no.vmf")], cwd=HERE, capture_output=True, text=True)
  assert r.returncode != 0 and "only http" in r.stderr
  print("ok link")

  # tones become heights, every step stays walkable
  sys.path.insert(0, HERE)
  import image2vmf
  import MapTile
  import sites
  shade = Image.fromarray(numpy.tile(numpy.linspace(60, 255, 300, dtype=numpy.uint8), (200, 1))).convert("RGB")
  draw = ImageDraw.Draw(shade)
  for x in (60, 150, 240):
    draw.rectangle((x, 0, x + 6, 130), fill=(x, 20, 20))
  shade.save(os.path.join(tmp, "shade.png"))
  out = os.path.join(tmp, "shade.vmf")
  info = image2vmf.build(os.path.join(tmp, "shade.png"), out, mode="photo")
  check(out)
  rgb = image2vmf.colours(image2vmf.load(os.path.join(tmp, "shade.png")), (60, 90))
  floor = numpy.zeros((60, 90), dtype=bool)
  floor[3:-3, 3:-3] = True
  level = image2vmf.floor_levels(rgb, floor, [(30, 80)], 6)
  assert level.max() == 3 and level[30, 80] == 0
  for axis in (0, 1):
    both = floor & numpy.roll(floor, 1, axis)
    assert abs(level - numpy.roll(level, 1, axis))[both].max() <= 1
  assert info["steps"] > 0
  tile = MapTile.MapTile()
  tile.map = image2vmf.VMFFile().fromfile(out)
  assert sites.build(tile.map.root)["route_length"] > 1000  # walks start to finale with 16 unit steps
  flat = image2vmf.build(os.path.join(tmp, "shade.png"), os.path.join(tmp, "flat.vmf"), flat=True)
  assert flat["steps"] == 0
  print("ok tones: %d walls, %d raised floor pieces" % (info["walls"], info["steps"]))
