"""Turn any picture, from a file or a web link, into a playable L4D2 map.

usage: python3 image2vmf.py <image file or http(s) link> out.vmf [--mode auto|plan|photo] [--cell N] [--invert] [--max-size 160]

plan:  a floor plan or drawing. The lines become walls. Light areas are floor (dark ones when the lines are light).
photo: anything else. Strong outlines in the picture become walls, flat areas floor.
auto picks one of the two. Parts that would be cut off are joined by corridors, so every picture gives one walkable map,
with survivors at one end, the finale at the far end and supplies on the way.
Writes out.vmf, out_nav.cfg, out_finale.nut and out_preview.png. Needs Pillow.
"""
import argparse
import io
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import deque

import numpy

import ending
import MapTile
from make_tiles import Writer
from VMFFile import VMFFile

WALL_HEIGHT, SLAB = 160, 16


MAX_BYTES = 25 * 1024 * 1024


def download(url):
  """The bytes behind an http(s) link, and their content type."""
  if urllib.parse.urlparse(url).scheme not in ("http", "https"):
    raise SystemExit("only http and https links are fetched")
  request = urllib.request.Request(url, headers={"User-Agent": "l4d2-map-generator"})
  with urllib.request.urlopen(request, timeout=30) as response:
    data = response.read(MAX_BYTES + 1)
    kind = response.headers.get("Content-Type", "")
  if len(data) > MAX_BYTES:
    raise SystemExit("that file is larger than %d MB" % (MAX_BYTES // 2**20))
  return data, kind


def load(source):
  """A grayscale picture from a file or a link. A link to a web page uses the page's preview image (og:image)."""
  from PIL import Image
  Image.MAX_IMAGE_PIXELS = 60_000_000
  if re.match(r"(?i)[a-z][a-z0-9+.-]+://", source):
    data, kind = download(source)
    if "html" in kind.lower():
      page = data.decode("utf-8", "replace")
      found = re.search(r"""(?is)<meta[^>]+(?:og:image|twitter:image)["'][^>]*?content=["']([^"']+)""", page) or \
          re.search(r"""(?is)<meta[^>]+content=["']([^"']+)["'][^>]*?(?:og:image|twitter:image)""", page)
      if not found:
        raise SystemExit("that link is a web page without a preview image; link the image itself")
      data, kind = download(urllib.parse.urljoin(source, found.group(1).replace("&amp;", "&")))
    source = io.BytesIO(data)
  try:
    image = Image.open(source).convert("RGBA")
  except OSError as error:
    raise SystemExit("not a picture Pillow can read: %s" % error)
  return Image.alpha_composite(Image.new("RGBA", image.size, "white"), image).convert("L")


def otsu(gray):
  """The brightness that best splits the picture in two."""
  counts = numpy.bincount(gray.ravel(), minlength=256).astype(float)
  below = numpy.cumsum(counts)
  weight = numpy.cumsum(counts * numpy.arange(256))
  above = below[-1] - below
  with numpy.errstate(divide="ignore", invalid="ignore"):
    spread = below * above * (weight / below - (weight[-1] - weight) / above) ** 2
  return int(numpy.nanargmax(numpy.where((below > 0) & (above > 0), spread, 0)))


def is_drawing(gray):
  """Mostly two flat tones: a plan, a sketch or a logo rather than a photo."""
  split = otsu(gray)
  dark, light = gray[gray <= split], gray[gray > split]
  if not len(dark) or not len(light):
    return True
  return ((abs(gray.astype(int) - numpy.median(dark)) < 30) | (abs(gray.astype(int) - numpy.median(light)) < 30)).mean() > 0.85


def thickness(mask):
  """How much of the True area survives shrinking by one pixel: low for thin lines."""
  return clear_of_walls(mask).sum() / max(mask.sum(), 1)


def drawing_floor(gray, threshold=None):
  floor = gray > (otsu(gray) if threshold is None else threshold)
  if floor.any() and not floor.all() and thickness(floor) < 0.3 and thickness(~floor) > thickness(floor):
    floor = ~floor  # light lines on a dark background
  return floor


def photo_floor(gray, walls=0.18):
  """The strongest outlines become walls."""
  soft = gray.astype(float)
  for axis in (0, 1):
    soft = (numpy.roll(soft, 1, axis) + 2*soft + numpy.roll(soft, -1, axis)) / 4
  dy, dx = numpy.gradient(soft)
  edge = numpy.hypot(dx, dy)
  return edge <= max(numpy.quantile(edge, 1 - walls), 2.0)


def open_cells(source, threshold=None, invert=False, max_size=160, mode="auto"):
  """True where there is floor. Row 0 is the south edge."""
  from PIL import Image
  image = load(source) if isinstance(source, str) else source
  full = numpy.array(image)
  if mode == "auto":
    probe = image.copy()
    probe.thumbnail((512, 512), Image.NEAREST)
    mode = "plan" if is_drawing(numpy.array(probe)) else "photo"
  scale = min(max_size / max(full.shape), 1.0)
  size = (max(int(full.shape[1]*scale), 1), max(int(full.shape[0]*scale), 1))
  if max(size) < 48:  # a tiny picture is scaled up, so there is somewhere to walk
    grow = 48 / max(size)
    size = (int(size[0]*grow), int(size[1]*grow))
  gray = numpy.array(image.resize(size, Image.BOX))[::-1]
  floor = drawing_floor(gray, threshold) if mode == "plan" else photo_floor(gray)
  if invert:
    floor = ~floor
  floor = numpy.pad(floor, 3, constant_values=False)  # always closed
  return floor


def join_areas(floor, smallest=24):
  """Carves corridors until every open area of some size is part of one. Returns (floor, corridors)."""
  floor = floor.copy()
  rows, cols = floor.shape
  corridors = 0
  while True:
    wide = clear_of_walls(floor)
    left, areas = set(map(tuple, numpy.argwhere(wide).tolist())), []
    while left:
      area = set(distances(wide, min(left)))
      left -= area
      if len(area) >= smallest:
        areas.append(area)
    if not areas:
      if floor[3:-3, 3:-3].all():
        return floor, corridors
      floor[3:-3, 3:-3] = True  # nothing walkable anywhere: one open hall
      continue
    areas.sort(key=len, reverse=True)
    if len(areas) == 1:
      return floor, corridors
    # one breadth-first search from the largest area, through walls, links every other area on the way
    came = {c: None for c in areas[0]}
    queue = deque(sorted(areas[0]))
    owner = {c: i for i, area in enumerate(areas[1:], 1) for c in area}
    reached = set()
    while queue and len(reached) < len(areas) - 1:
      y, x = queue.popleft()
      for n in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
        if 3 <= n[0] < rows - 3 and 3 <= n[1] < cols - 3 and n not in came:
          came[n] = (y, x)
          queue.append(n)
          if n in owner and owner[n] not in reached:
            reached.add(owner[n])
            corridors += 1
            step = n
            while step is not None:
              floor[step[0] - 2:step[0] + 3, step[1] - 2:step[1] + 3] = True
              step = came[step]
    if not reached:
      return floor, corridors


def clear_of_walls(floor):
  """Cells whose eight neighbours are floor too: room for a survivor and a doorframe."""
  wide = floor.copy()
  for dy in (-1, 0, 1):
    for dx in (-1, 0, 1):
      wide &= numpy.roll(numpy.roll(floor, dy, 0), dx, 1)
  return wide


def distances(wide, start):
  seen = {start: 0}
  queue = deque([start])
  while queue:
    y, x = queue.popleft()
    for n in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
      if wide[n] and n not in seen:
        seen[n] = seen[(y, x)] + 1
        queue.append(n)
  return seen


def largest_area(wide):
  left, best = set(map(tuple, numpy.argwhere(wide).tolist())), []
  while left:
    area = distances(wide, min(left))
    left -= set(area)
    if len(area) > len(best):
      best = list(area)
  return best


def rectangles(mask):
  """Covers the True cells with few rectangles: (x0, y0, x1, y1), end exclusive."""
  left = mask.copy()
  rows, cols = left.shape
  out = []
  for y in range(rows):
    x = 0
    while x < cols:
      if not left[y, x]:
        x += 1
        continue
      end = x
      while end < cols and left[y, end]:
        end += 1
      top = y + 1
      while top < rows and left[top, x:end].all():
        top += 1
      left[y:top, x:end] = False
      out.append((x, y, end, top))
      x = end
  return out


def convert(floor, outfile, cell=None):
  cell = cell or min(max(6144 // max(floor.shape), 32), 64)
  floor, corridors = join_areas(floor)
  wide = clear_of_walls(floor)
  area = largest_area(wide)
  if len(area) < 40:
    raise SystemExit("no open area big enough to play in: try --invert, --threshold or a larger --max-size")
  # the two ends of the area: farthest from an arbitrary cell, then farthest from that one
  first = max(distances(wide, area[0]).items(), key=lambda kv: kv[1])[0]
  far = distances(wide, first)
  last, length = max(far.items(), key=lambda kv: kv[1])
  route = [last]
  while far[route[-1]]:
    y, x = route[-1]
    route.append(next(n for n in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)) if far.get(n) == far[(y, x)] - 1))
  route.reverse()
  if length * cell < 512:
    raise SystemExit("the open area is too small to walk through: raise --cell or use a larger plan")

  rows, cols = floor.shape
  ox, oy = -cols*cell//2, -rows*cell//2
  if max(cols, rows)*cell > 32000:
    raise SystemExit("map larger than the world: lower --cell or --max-size")

  def at(c, z=4):
    return (ox + c[1]*cell + cell//2, oy + c[0]*cell + cell//2, z)

  w = Writer()
  w.world_brush((ox, oy, -SLAB), (ox + cols*cell, oy + rows*cell, 0))
  w.world_brush((ox, oy, WALL_HEIGHT), (ox + cols*cell, oy + rows*cell, WALL_HEIGHT + SLAB))
  # only walls that touch floor are built; solid rock behind them is left empty
  near = numpy.zeros_like(floor)
  for dy in (-1, 0, 1):
    for dx in (-1, 0, 1):
      near |= numpy.roll(numpy.roll(floor, dy, 0), dx, 1)
  walls = rectangles(near & ~floor)
  if len(walls) > 4000:
    raise SystemExit("%d wall pieces is too much detail to compile: lower --max-size" % len(walls))
  for x0, y0, x1, y1 in walls:
    w.world_brush((ox + x0*cell, oy + y0*cell, 0), (ox + x1*cell, oy + y1*cell, WALL_HEIGHT))
  step = max(256//cell, 1)
  for c in area:
    if c[0] % step == 0 and c[1] % step == 0:
      w.point("light", at(c, WALL_HEIGHT - 8), _light="255 244 224 200", _distance="0", style="0")
  for i, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (-1, 0))):
    w.point("info_survivor_position", at((first[0] + dy, first[1] + dx)), angles="0 90 0", Order=str(i + 1))
  w.point("info_player_start", at(first), angles="0 90 0")
  for c, tag in ((first, "start"), (last, "finale")):
    for dx in (-1, 1):
      w.point("info_null", at((c[0], c[1] + dx)), targetname=tag)
  # supplies: guns and medkits where survivors start, ammo and pills along the way
  near_start = sorted(far, key=far.get)
  for i, name in enumerate(("weapon_smg_spawn", "weapon_pumpshotgun_spawn", "weapon_ammo_spawn", "weapon_pain_pills_spawn") + ("weapon_first_aid_kit_spawn",)*4):
    c = min(near_start, key=lambda n, w=2 + i: abs(far[n] - w))
    w.point(name, (at(c)[0] + 12*(i % 3 - 1), at(c)[1] + 12*(i//3 - 1), 8), count="1", angles="0 0 0")
  for share in (0.33, 0.66):
    c = route[int(share*(len(route) - 1))]
    for i, name in enumerate(("weapon_ammo_spawn", "weapon_pain_pills_spawn")):
      w.point(name, (at(c)[0] + 16*i, at(c)[1], 8), count="1", angles="0 0 0")
  for c in sorted(far, key=far.get)[::max(len(far)//12, 1)]:
    w.point("info_null", at(c), targetname="walkable")

  with open(outfile, "w", newline="\n") as handle:
    handle.write(w.text())
  base = MapTile.MapTile()
  base.map = VMFFile().fromfile(outfile)
  stem = os.path.splitext(outfile)[0]
  name = os.path.basename(stem)
  with open(outfile, "a", newline="\n") as handle:
    handle.write(ending.entities(w.ids, ending.finale_point(base.map.root), name + "_finale"))
  with open(stem + "_nav.cfg", "w", newline="\n") as handle:
    handle.write(base.generateNavMeshScript())
  ending.write_script(os.path.dirname(os.path.abspath(outfile)), name)
  preview(floor, route, stem + "_preview.png")
  return {"size": (cols, rows), "walls": len(walls), "walk": length*cell, "corridors": corridors, "cell": cell}


def preview(floor, route, path):
  """The layout seen from above: walls dark, the way through in blue, start green, finale red."""
  from PIL import Image, ImageDraw
  scale = max(640 // max(floor.shape), 2)
  rgb = numpy.where(floor[..., None], (215, 215, 205), (45, 45, 55)).astype(numpy.uint8)
  image = Image.fromarray(rgb[::-1]).resize((floor.shape[1]*scale, floor.shape[0]*scale), Image.NEAREST)
  draw = ImageDraw.Draw(image)
  points = [(x*scale + scale//2, (floor.shape[0] - 1 - y)*scale + scale//2) for y, x in route]
  draw.line(points, fill=(60, 120, 220), width=max(scale//2, 1))
  for (x, y), colour in ((points[0], (30, 160, 60)), (points[-1], (210, 40, 40))):
    draw.ellipse((x - 2*scale, y - 2*scale, x + 2*scale, y + 2*scale), fill=colour)
  image.save(path)


def build(source, outfile, mode="auto", cell=None, threshold=None, invert=False, max_size=160):
  """Image (file or link) to map. Shrinks the picture further while it has too much detail to compile."""
  image = load(source)
  while True:
    floor = open_cells(image, threshold, invert, max_size, mode)
    joined, _ = join_areas(floor)
    if len(rectangles(clear_of_walls(~joined) | ~joined)) <= 1800 or max_size <= 64:
      return convert(floor, outfile, cell)
    max_size = int(max_size*0.8)


def main(argv):
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument("image", help="a picture file, or an http(s) link to one (or to a page with a preview image)")
  parser.add_argument("outfile")
  parser.add_argument("--mode", choices=("auto", "plan", "photo"), default="auto")
  parser.add_argument("--cell", type=int, help="units per pixel of the shrunk picture (default: chosen from its size)")
  parser.add_argument("--threshold", type=int, help="plan mode: brightness above which a pixel is floor (default: automatic)")
  parser.add_argument("--invert", action="store_true", help="swap walls and floor")
  parser.add_argument("--max-size", type=int, default=160, help="shrink the picture to at most this many pixels a side")
  args = parser.parse_args(argv)
  info = build(args.image, args.outfile, args.mode, args.cell, args.threshold, args.invert, args.max_size)
  print("%d x %d cells of %d units, %d wall pieces, %d corridor(s) added, %d units from start to finale" %
        (info["size"] + (info["cell"], info["walls"], info["corridors"], info["walk"])))
  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
