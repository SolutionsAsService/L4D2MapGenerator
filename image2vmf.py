"""Turn a floor plan picture into a playable L4D2 map: dark pixels are walls, light pixels are floor.

usage: python3 image2vmf.py plan.png out.vmf [--cell 32] [--threshold 128] [--invert] [--max-size 256]

Each pixel of the (shrunk) picture is one cell of --cell units. Survivors start at one end of the largest open area and
the finale is at the farthest walkable point from it. Writes out.vmf, out_nav.cfg and out_finale.nut. Needs Pillow.
"""
import argparse
import os
import sys
from collections import deque

import numpy

import ending
import MapTile
from make_tiles import Writer
from VMFFile import VMFFile

WALL_HEIGHT, SLAB = 160, 16


def open_cells(path, threshold, invert, max_size):
  """True where the picture shows floor. Row 0 is the south edge."""
  from PIL import Image
  image = Image.open(path).convert("RGBA")
  image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image).convert("L")
  image.thumbnail((max_size, max_size), Image.BOX)
  floor = numpy.array(image)[::-1] >= threshold
  if invert:
    floor = ~floor
  floor[0, :] = floor[-1, :] = floor[:, 0] = floor[:, -1] = False  # always closed
  return floor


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


def convert(floor, outfile, cell=32):
  wide = clear_of_walls(floor)
  area = largest_area(wide)
  if len(area) < 40:
    raise SystemExit("no open area big enough to play in: try --invert, --threshold or a larger --max-size")
  # the two ends of the area: farthest from an arbitrary cell, then farthest from that one
  first = max(distances(wide, area[0]).items(), key=lambda kv: kv[1])[0]
  far = distances(wide, first)
  last, length = max(far.items(), key=lambda kv: kv[1])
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
  return {"size": (cols, rows), "walls": len(walls), "walk": length*cell}


def main(argv):
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument("image")
  parser.add_argument("outfile")
  parser.add_argument("--cell", type=int, default=32, help="units per pixel (default 32)")
  parser.add_argument("--threshold", type=int, default=128, help="brightness from which a pixel is floor")
  parser.add_argument("--invert", action="store_true", help="light lines on a dark background")
  parser.add_argument("--max-size", type=int, default=256, help="shrink the picture to at most this many pixels a side")
  args = parser.parse_args(argv)
  info = convert(open_cells(args.image, args.threshold, args.invert, args.max_size), args.outfile, args.cell)
  print("%d x %d cells, %d wall pieces, %d units from start to finale" % (info["size"] + (info["walls"], info["walk"])))
  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
