"""Minimal VPK v1 reader/writer (single `_dir`-less archive, data embedded after the tree).

This is the container Source games load from `left4dead2/addons/*.vpk`. Format (Valve Developer Community, "VPK"):
header = signature 0x55AA1234, version 1, tree size; tree = ext / path / filename strings (NUL terminated, each level
closed by an empty string), each file followed by crc32, preload bytes (0), archive index (0x7FFF = data follows the
tree), offset, length, terminator 0xFFFF.
Verified here only by reading our own output back; whether L4D2 mounts the result needs the game.
"""
import os
import struct
import sys
import zlib

SIGNATURE = 0x55AA1234
EMBEDDED = 0x7FFF


def _norm(part):
  return part if part else " "


def write(directory, out_path):
  """Packs every file under directory (paths relative to it, '/' separated). Returns the file count."""
  tree = {}
  data = bytearray()
  count = 0
  for root, _dirs, files in os.walk(directory):
    for name in sorted(files):
      full = os.path.join(root, name)
      rel = os.path.relpath(full, directory).replace(os.sep, "/")
      path, _, fname = rel.rpartition("/")
      stem, dot, ext = fname.rpartition(".")
      if not dot:
        stem, ext = fname, ""
      with open(full, "rb") as handle:
        blob = handle.read()
      tree.setdefault(_norm(ext), {}).setdefault(_norm(path), []).append((stem, zlib.crc32(blob) & 0xFFFFFFFF, len(data), len(blob)))
      data += blob
      count += 1
  body = bytearray()
  for ext in sorted(tree):
    body += ext.encode() + b"\0"
    for path in sorted(tree[ext]):
      body += path.encode() + b"\0"
      for stem, crc, offset, length in sorted(tree[ext][path]):
        body += stem.encode() + b"\0" + struct.pack("<IHHIIH", crc, 0, EMBEDDED, offset, length, 0xFFFF)
      body += b"\0"
    body += b"\0"
  body += b"\0"
  with open(out_path, "wb") as handle:
    handle.write(struct.pack("<III", SIGNATURE, 1, len(body)) + bytes(body) + bytes(data))
  return count


def read(path):
  """Returns {relative path: bytes}; raises ValueError on a bad signature or CRC."""
  raw = open(path, "rb").read()
  sig, version, tree_size = struct.unpack_from("<III", raw, 0)
  if sig != SIGNATURE or version != 1:
    raise ValueError("not a VPK v1 file")
  pos = 12
  base = 12 + tree_size

  def cstr():
    nonlocal pos
    end = raw.index(b"\0", pos)
    text = raw[pos:end].decode()
    pos = end + 1
    return text

  files = {}
  while True:
    ext = cstr()
    if not ext:
      break
    while True:
      path = cstr()
      if not path:
        break
      while True:
        stem = cstr()
        if not stem:
          break
        crc, preload, archive, offset, length, term = struct.unpack_from("<IHHIIH", raw, pos)
        pos += 18
        if term != 0xFFFF or archive != EMBEDDED or preload:
          raise ValueError("unsupported entry %s" % stem)
        blob = raw[base + offset: base + offset + length]
        if zlib.crc32(blob) & 0xFFFFFFFF != crc:
          raise ValueError("CRC mismatch for %s" % stem)
        name = stem + ("" if ext == " " else "." + ext)
        files[(name if path == " " else path + "/" + name)] = blob
  return files


if __name__ == "__main__":
  if len(sys.argv) == 3 and sys.argv[1] == "--list":
    for name, blob in sorted(read(sys.argv[2]).items()):
      print("%8d  %s" % (len(blob), name))
  elif len(sys.argv) == 3:
    print("packed %d file(s) into %s" % (write(sys.argv[1], sys.argv[2]), sys.argv[2]))
  else:
    sys.exit("usage: vpk.py <dir> <out.vpk>   |   vpk.py --list <file.vpk>")
