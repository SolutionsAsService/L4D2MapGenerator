"""Positions a game mode needs, taken from a generated map: the start-to-finale route, spread-out spots and tile doorways.

Written as a Squirrel file the SHADW modes include (scripts/vscripts/shadw_sites/<map>.nut). Walkability is a voxel
approximation of the brushes (16 units, bounding boxes), not the nav mesh.
"""
import math
from collections import deque

import numpy

import validate_vmf
from VMFNode import getBounds

VOXEL = validate_vmf.VOXEL
HEIGHT = 5  # free voxels a survivor needs (80 units)


def _boxes(root):
  for solid in root.FindRecurse(lambda n: n.name == "solid" and not validate_vmf.is_trigger(n)):
    points = numpy.array([side.plane for side in solid.children if side.name == "side" and side.plane is not None]).reshape(-1, 3)
    if len(points):
      yield points.min(axis=0), points.max(axis=0)


class Grid:
  def __init__(self, root):
    boxes = list(_boxes(root))
    self.low = numpy.min([b[0] for b in boxes], axis=0) - 2*VOXEL
    high = numpy.max([b[1] for b in boxes], axis=0) + 2*VOXEL
    solid = numpy.zeros(tuple(int(x) for x in numpy.ceil((high - self.low)/VOXEL)), dtype=bool)
    for lo, hi in boxes:
      a = numpy.floor((lo - self.low)/VOXEL).astype(int)
      b = numpy.ceil((hi - self.low)/VOXEL).astype(int)
      solid[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = True
    self.solid = solid

  def standable(self, clearance):
    """Cells with floor below, headroom above and `clearance` free cells to each side."""
    free = ~self.solid
    column = free.copy()
    for up in range(1, HEIGHT):
      column &= numpy.roll(free, -up, axis=2)
    wide = column.copy()
    for axis in (0, 1):
      spread = wide.copy()
      for d in range(1, clearance + 1):
        spread &= numpy.roll(wide, d, axis=axis) & numpy.roll(wide, -d, axis=axis)
      wide = spread
    return wide & numpy.roll(self.solid, 1, axis=2)

  def point(self, cell):
    x, y, z = cell
    return [int(self.low[0] + (x + 0.5)*VOXEL), int(self.low[1] + (y + 0.5)*VOXEL), int(self.low[2] + z*VOXEL)]

  def nearest(self, stand, origin):
    cells = numpy.argwhere(stand)
    if not len(cells):
      return None
    target = (numpy.array(origin) - self.low)/VOXEL
    return tuple(int(v) for v in cells[numpy.argmin(((cells + [0.5, 0.5, 0] - target)**2).sum(axis=1))])


def _search(stand, start):
  """Breadth-first over walking steps (16 units up or down at most). Returns {cell: previous cell}."""
  came = {start: None}
  queue = deque([start])
  while queue:
    x, y, z = queue.popleft()
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
      for dz in (0, 1, -1):
        n = (x + dx, y + dy, z + dz)
        if n not in came and all(0 <= n[i] < stand.shape[i] for i in range(3)) and stand[n]:
          came[n] = (x, y, z)
          queue.append(n)
  return came


def build(root, joins=()):
  """root: the parsed map. joins: [(x, y, z, yaw)] doorways between tiles. Raises ValueError without a walkable route."""
  def entities(name, targetname=None):
    return root.FindRecurse(lambda n: n.name == "entity" and n.properties.get("classname") == name
                            and (targetname is None or n.properties.get("targetname") == targetname))
  starts = entities("info_survivor_position") or entities("info_player_start")
  finales = entities("info_null", "finale")
  if not starts or not finales:
    raise ValueError("the map needs a survivor position and finale markers")
  grid = Grid(root)
  goal_origin = numpy.mean([f.origin for f in finales], axis=0)
  for clearance in (2, 1, 0):  # prefer a route with room for a vehicle
    stand = grid.standable(clearance)
    start, goal = grid.nearest(stand, starts[0].origin), grid.nearest(stand, goal_origin)
    if start is None:
      continue
    came = _search(stand, start)
    if goal in came:
      break
  else:
    raise ValueError("no walkable route from the start to the finale")
  path = [goal]
  while came[path[-1]] is not None:
    path.append(came[path[-1]])
  path = [grid.point(c) for c in reversed(path)]
  route = path[::12]
  if route[-1] != path[-1]:
    route.append(path[-1])

  # farthest-point spread over everything reachable, starting away from the start
  cells = sorted(came)[::7]
  points = numpy.array([grid.point(c) for c in cells], dtype=float)
  distance = numpy.linalg.norm(points - path[0], axis=1)
  spots = []
  for _ in range(6):
    best = int(numpy.argmax(distance))
    spots.append([int(v) for v in points[best]])
    distance = numpy.minimum(distance, numpy.linalg.norm(points - points[best], axis=1))
  return {"route": route, "finale": path[-1], "spots": spots, "doors": [[int(round(v)) for v in j] for j in joins],
          "route_length": int(sum(math.dist(a, b) for a, b in zip(route, route[1:])))}


def squirrel(sites):
  def rows(name):
    return "\t%s = [\n%s\n\t]" % (name, ",\n".join("\t\t[%s]" % ", ".join(str(v) for v in p) for p in sites[name]))
  return "// Written by L4D2MapGenerator (sites.py).\nSITES <- {\n%s,\n%s,\n%s,\n\tfinale = [%s]\n}\n" % (
    rows("route"), rows("spots"), rows("doors"), ", ".join(str(v) for v in sites["finale"]))


def doorway(plane, direction):
  """Centre of a portal at floor height, with the yaw of a barrier lying across it."""
  low, high = getBounds(plane)
  return ((low[0] + high[0])/2, (low[1] + high[1])/2, low[2], 90 if direction in ("east", "west") else 0)
