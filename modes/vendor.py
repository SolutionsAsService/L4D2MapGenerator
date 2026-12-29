"""The modes' source is shadw-modding; this copies them here. usage: vendor.py <shadw-modding checkout> [--check]"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
MODES = ("shadwlaststand", "shadwconvoy", "shadwextraction", "shadwblackout")


def main(argv):
  source = pathlib.Path(argv[0])
  files = {HERE / "shadw_core.nut": source / "adapters/l4d2-mutation/lib/vscripts/shadw_core.nut",
           HERE / "vpk.py": source / "adapters/l4d2-hammer/lib/l4d2gen/vpk.py"}
  for mode in MODES:
    addon = source / "mods" / mode / "addon"
    for path in addon.rglob("*"):
      if path.is_file():
        files[HERE / mode / path.relative_to(addon)] = path
  stale = [dst for dst, src in files.items() if not dst.exists() or dst.read_bytes() != src.read_bytes()]
  if "--check" not in argv:
    for dst in stale:
      dst.parent.mkdir(parents=True, exist_ok=True)
      dst.write_bytes(files[dst].read_bytes())
  print("%d of %d files %s" % (len(stale), len(files), "differ" if "--check" in argv else "updated"))
  return 1 if stale and "--check" in argv else 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
