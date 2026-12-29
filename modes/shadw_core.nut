// shadw_core: shared helpers for SHADW Left 4 Dead 2 mutations. Included by each mode script.
// A mode defines ModeTick(dt), ModeCommand(player, words) and ModeHelp(), and may define ModeKill(params) / ModeFire(params).

SHADW_USE <- 32            // IN_USE button bit
SHADW_TICK <- 0.1

shadw <- { started = false, last = 0.0, thinker = null, holds = {}, over = false }

function Say(msg) { printl("[SHADW] " + msg); ClientPrint(null, 3, "\x04[SHADW]\x01 " + msg) }
function Center(msg) { ClientPrint(null, 4, msg) }

// Positions for this map, if a map generator exported them (scripts/vscripts/shadw_sites/<map>.nut defines SITES).
// Stock maps have none, and every mode then finds its own spots.
function Sites()
{
	if (!("SITES" in this))
	{
		try { IncludeScript("shadw_sites/" + Director.GetMapName(), this) } catch (e) {}
		if (!("SITES" in this)) this.SITES <- null
	}
	return SITES
}

function Vec(a) { return Vector(a[0], a[1], a[2]) }

function Players()
{
	local out = [], p = null
	while (p = Entities.FindByClassname(p, "player")) out.append(p)
	return out
}

// Survivors who are on their feet.
function Survivors()
{
	local out = []
	foreach (p in Players())
		if (p.IsSurvivor() && !p.IsDead() && !p.IsDying() && !p.IsIncapacitated()) out.append(p)
	return out
}

function Dist(a, b) { return (a - b).Length() }

function Near(list, pos, radius)
{
	local out = []
	foreach (e in list) if (Dist(e.GetOrigin(), pos) <= radius) out.append(e)
	return out
}

// Common, witch and special infected within radius.
function InfectedNear(pos, radius)
{
	local out = []
	foreach (cls in ["infected", "witch"])
	{
		local e = null
		while (e = Entities.FindByClassnameWithin(e, cls, pos, radius)) out.append(e)
	}
	foreach (p in Players())
		if (!p.IsSurvivor() && !p.IsDead() && !p.IsDying() && Dist(p.GetOrigin(), pos) <= radius) out.append(p)
	return out
}

function Holding(player, classname)
{
	local w = player.GetActiveWeapon()
	return w != null && w.GetClassname() == classname
}

function Using(player) { return (player.GetButtonMask() & SHADW_USE) != 0 }

// True once `player` has held USE for `seconds` on the thing called `key`. Letting go resets it.
function Hold(player, key, active, seconds, dt)
{
	local id = player.GetPlayerUserId() + ":" + key
	if (!active) { if (id in shadw.holds) delete shadw.holds[id]; return false }
	local t = (id in shadw.holds ? shadw.holds[id] : 0.0) + dt
	if (t >= seconds) { delete shadw.holds[id]; return true }
	shadw.holds[id] <- t
	return false
}

// A reachable point between minr and maxr from a survivor (the nav mesh decides where).
function Spot(player, minr, maxr)
{
	local best = null
	for (local i = 0; i < 12; i++)
	{
		local v = player.TryGetPathableLocationWithin(maxr)
		if (best == null || Dist(v, player.GetOrigin()) > Dist(best, player.GetOrigin())) best = v
		if (Dist(best, player.GetOrigin()) >= minr) break
	}
	return best
}

function Prop(model, pos, yaw, solid)
{
	PrecacheModel(model)
	return SpawnEntityFromTable("prop_dynamic", { model = model, origin = pos, angles = "0 " + yaw + " 0", solid = solid })
}

function Item(classname, pos)
{
	return SpawnEntityFromTable(classname, { origin = pos + Vector(0, 0, 24) })
}

function Remove(e) { if (e != null && e.IsValid()) e.Kill() }

// Special infected types: 1 smoker, 2 boomer, 3 hunter, 4 spitter, 5 jockey, 6 charger, 8 tank.
function Special(type, player)
{
	ZSpawn({ type = type, pos = Spot(player, 500, 1200), ang = QAngle(0, 0, 0) })
}

function Horde()
{
	Director.PlayMegaMobWarningSounds()
	Director.ResetMobTimer()
}

function Options(table)
{
	local o = ("SessionOptions" in getroottable()) ? ::SessionOptions : DirectorScript.GetDirectorOptions()
	if (o == null) return
	foreach (k, v in table) o[k] <- v
}

// Finale-style ending: everyone made it.
function Win(msg)
{
	if (shadw.over) return
	shadw.over = true
	Say(msg)
	local e = SpawnEntityFromTable("env_outtro_stats", {})
	DoEntFire("!self", "RollStatsCrawl", "", 3.0, null, e)
}

function Shadw_Tick()
{
	local now = Time()
	local dt = now - shadw.last
	shadw.last = now
	if (dt <= 0.0 || dt > 1.0) dt = SHADW_TICK
	if (!shadw.over) ModeTick(dt)
}

function Shadw_Start()
{
	if (shadw.thinker != null && shadw.thinker.IsValid()) return
	shadw.started = true
	printl("[SHADW] started, map positions: " + (Sites() == null ? "none" : "from generator"))
	shadw.last = Time()
	shadw.thinker = SpawnEntityFromTable("info_target", { targetname = "shadw_thinker" })
	shadw.thinker.ValidateScriptScope()
	local scope = this
	shadw.thinker.GetScriptScope().Think <- function() { scope.Shadw_Tick(); return 0.1 }
	AddThinkToEnt(shadw.thinker, "Think")
	Say("Type !help in chat.")
}

function OnGameplayStart() { Shadw_Start() }
function OnGameEvent_player_left_safe_area(params) { Shadw_Start() }

function OnGameEvent_player_say(params)
{
	local text = params.text
	if (text.len() < 2 || text.slice(0, 1) != "!") return
	local player = GetPlayerFromUserID(params.userid)
	if (player == null || !player.IsSurvivor()) return
	Shadw_Start()
	local words = split(text.slice(1).tolower(), " ")
	if (words.len() == 0) return
	if (words[0] == "help") foreach (line in ModeHelp()) Say(line)
	else ModeCommand(player, words)
}

function OnGameEvent_infected_death(params) { if ("ModeKill" in this) ModeKill({ attacker = ("attacker" in params) ? params.attacker : 0, victim = "common" }) }

function OnGameEvent_player_death(params)
{
	if (!("ModeKill" in this) || !("userid" in params)) return
	local dead = GetPlayerFromUserID(params.userid)
	if (dead == null || dead.IsSurvivor()) return
	ModeKill({ attacker = ("attacker" in params) ? params.attacker : 0, victim = dead.GetZombieType() == 8 ? "tank" : "special" })
}

function OnGameEvent_weapon_fire(params) { if ("ModeFire" in this) ModeFire(params) }
