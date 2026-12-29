"""The ending of a generated map: a radio that starts the finale, an escape vehicle, and the zone that wins it.

The same entities the Doom campaigns use. Appended as text, because the VMF tree keeps only one output of each name.
A map also needs its finale script (scripts/vscripts/<map>_finale.nut) and FINALE areas in its nav mesh.
"""
import os

from make_tiles import Writer

TRIGGER = "TOOLS/TOOLSTRIGGER"

FINALE_SCRIPT = """// Waves, tanks and pauses, then the vehicle arrives.
PANIC <- 0
TANK <- 1
DELAY <- 2

DirectorOptions <-
{
	A_CustomFinale_StageCount = 9

	A_CustomFinale1 = PANIC
	A_CustomFinaleValue1 = 1
	A_CustomFinale2 = DELAY
	A_CustomFinaleValue2 = 12
	A_CustomFinale3 = PANIC
	A_CustomFinaleValue3 = 1
	A_CustomFinale4 = TANK
	A_CustomFinaleValue4 = 1
	A_CustomFinale5 = DELAY
	A_CustomFinaleValue5 = 10
	A_CustomFinale6 = PANIC
	A_CustomFinaleValue6 = 2
	A_CustomFinale7 = TANK
	A_CustomFinaleValue7 = 2
	A_CustomFinale8 = DELAY
	A_CustomFinaleValue8 = 15
	A_CustomFinale9 = PANIC
	A_CustomFinaleValue9 = 2

	CommonLimit = 30
	MegaMobSize = 40
	MaxSpecials = 6
	DominatorLimit = 3
	SpecialRespawnInterval = 20
	TankLimit = 2
	WitchLimit = 0
	ProhibitBosses = false
}
"""


def finale_point(root):
  """The floor point in the middle of the finale markers (two info_null named "finale")."""
  marks = root.FindRecurse(lambda n: n.name == "entity" and n.properties.get("classname") == "info_null" and n.properties.get("targetname") == "finale")
  if not marks:
    raise ValueError("no finale markers")
  return [int(sum(m.origin[i] for m in marks) / len(marks)) for i in range(2)] + [int(min(m.origin[2] for m in marks)) - 4]


def entities(first_id, point, script, vehicle=None):
  """VMF text of the ending, with ids above first_id."""
  w = Writer()
  w.ids = first_id
  x, y, z = point
  vx, vy, vz = vehicle or (x + 140, y, z)

  def entity(classname, origin=None, outputs=(), body="", **kv):
    text = 'entity\n{\n\t"id" "%d"\n\t"classname" "%s"\n' % (w.nid(), classname)
    text += "".join('\t"%s" "%s"\n' % item for item in kv.items())
    if origin:
      text += '\t"origin" "%d %d %d"\n' % origin
    if outputs:
      text += "\tconnections\n\t{\n" + "".join('\t\t"%s" "%s,%s,%s,0,-1"\n' % o for o in outputs) + "\t}\n"
    return text + body + "}\n"

  zone = w.brush((x - 240, y - 240, z - 8), (x + 240, y + 240, z + 160), material=TRIGGER,
                 face_material={f: TRIGGER for f in "SNWETB"})
  return "".join((
    entity("trigger_finale", (x, y, z + 4), [("FinaleEscapeStarted", "shadw_vehicle", "Alpha", "255"),
                                             ("FinaleEscapeStarted", "shadw_escape_zone", "Enable", "")],
           targetname="shadw_finale", type="2", ScriptFile=script, model="models/props/terror/hamradio.mdl", angles="0 0 0"),
    entity("prop_dynamic", (vx, vy, vz), targetname="shadw_vehicle", model="models/props_vehicles/hmmwv.mdl", solid="0",
           rendermode="1", renderamt="0", angles="0 90 0"),
    entity("trigger_multiple", None, [("OnEntireTeamStartTouch", "shadw_finale", "FinaleEscapeFinished", "")], zone,
           targetname="shadw_escape_zone", spawnflags="1", StartDisabled="1", entireteam="2", wait="1")))


def vmf_text(root, map_name):
  """The whole map with its ending."""
  return root.ToStringRecurse(0) + entities(root.GetMaximumIdRecurse(0), finale_point(root), map_name + "_finale")


def write_script(folder, map_name):
  path = os.path.join(folder, map_name + "_finale.nut")
  with open(path, "w", newline="\n") as handle:
    handle.write(FINALE_SCRIPT)
  return path
