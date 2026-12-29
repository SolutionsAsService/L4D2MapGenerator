// Last Stand: wave defence with a shop, barricades and traps.
MutationOptions <- { CommonLimit = 0, MaxSpecials = 0, TankLimit = 1, cm_CommonLimit = 0, cm_MaxSpecials = 0 }

IncludeScript("shadw_core", this)

BARRICADE_MODEL <- "models/props_fortifications/police_barrier001_128_reference.mdl"
BREAK_SECONDS <- 45.0
SHOP <- {
	pistol = { item = "pistol_magnum", cost = 150 }, smg = { item = "smg_silenced", cost = 200 },
	shotgun = { item = "autoshotgun", cost = 400 }, rifle = { item = "rifle_ak47", cost = 500 },
	sniper = { item = "sniper_military", cost = 500 }, ammo = { item = "ammo", cost = 100 },
	pills = { item = "pain_pills", cost = 150 }, medkit = { item = "first_aid_kit", cost = 350 },
	pipebomb = { item = "pipe_bomb", cost = 150 }, molotov = { item = "molotov", cost = 200 }
}
COMBOS <- [[], [3], [3, 2], [1, 3], [6, 4], [5, 2, 3], [6, 1, 4], [6, 5, 3, 4]]

ls <- { phase = "wait", wave = 0, timer = 0.0, quota = 0, kills = 0, hold = null, money = {}, barricades = [], traps = [] }

function ModeHelp()
{
	return ["!start - hold the spot you stand on", "!ready - next wave now", "!money / !shop / !buy <name>",
		"!barricade (150) - place one where you look", "!trap fire|acid (200) - armed where you stand"]
}

function Money(id) { return id in ls.money ? ls.money[id] : 0 }
function Pay(id, amount) { ls.money[id] <- Money(id) + amount }

function Spend(player, cost)
{
	local id = player.GetPlayerUserId()
	if (Money(id) < cost) { Say("Not enough money: " + Money(id) + " of " + cost); return false }
	Pay(id, -cost)
	return true
}

function Break()
{
	ls.phase = "break"
	ls.timer = BREAK_SECONDS
	Options({ cm_CommonLimit = 0, cm_MaxSpecials = 0, CommonLimit = 0, MaxSpecials = 0 })
	Say("Buy and build. Wave " + (ls.wave + 1) + " in " + BREAK_SECONDS.tointeger() + "s (!ready to start).")
}

function StartWave()
{
	ls.wave++
	ls.phase = "wave"
	ls.kills = 0
	ls.quota = 15 + 10 * ls.wave
	ls.timer = 180.0
	local combo = COMBOS[ls.wave < COMBOS.len() ? ls.wave : COMBOS.len() - 1]
	local limit = 15 + 3 * ls.wave
	if (limit > 40) limit = 40
	Options({ cm_CommonLimit = limit, CommonLimit = limit, cm_MaxSpecials = combo.len(), MaxSpecials = combo.len() })
	local team = Survivors()
	if (team.len() > 0)
	{
		foreach (type in combo) Special(type, team[RandomInt(0, team.len() - 1)])
		if (ls.wave % 5 == 0) { Special(8, team[0]); Say("TANK WAVE") }
	}
	Horde()
	Center("Wave " + ls.wave + " - kill " + ls.quota)
}

function ModeCommand(player, words)
{
	local cmd = words[0], id = player.GetPlayerUserId()
	if (cmd == "start" && ls.phase == "wait")
	{
		ls.hold = player.GetOrigin()
		foreach (p in Survivors()) Pay(p.GetPlayerUserId(), 500)
		Break()
	}
	else if (cmd == "ready" && ls.phase == "break") StartWave()
	else if (cmd == "money") Say(player.GetPlayerName() + ": " + Money(id))
	else if (cmd == "shop") foreach (name, entry in SHOP) Say(name + " " + entry.cost)
	else if (cmd == "buy" && words.len() > 1 && words[1] in SHOP)
	{
		if (ls.phase != "break") Say("The shop opens between waves.")
		else if (Spend(player, SHOP[words[1]].cost)) player.GiveItem(SHOP[words[1]].item)
	}
	else if (cmd == "barricade" && ls.phase != "wait" && Spend(player, 150))
	{
		local ang = player.EyeAngles()
		local forward = QAngle(0, ang.y, 0).Forward()
		local pos = player.GetOrigin() + forward * 64, yaw = ang.y + 90
		// On a generated map, a barricade placed near a doorway closes that doorway.
		if (Sites() != null)
			foreach (d in Sites().doors)
				if (Dist(player.GetOrigin(), Vec(d)) < 160) { pos = Vec(d); yaw = d[3]; break }
		ls.barricades.append({ ent = Prop(BARRICADE_MODEL, pos, yaw, 6), pos = pos, hp = 300.0 })
	}
	else if (cmd == "trap" && ls.phase != "wait" && words.len() > 1 && (words[1] == "fire" || words[1] == "acid") && Spend(player, 200))
	{
		ls.traps.append({ kind = words[1], pos = player.GetOrigin(), arm = 3.0 })
		Say(words[1] + " trap armed in 3s")
	}
}

function ModeKill(info)
{
	if (ls.phase != "wave") return
	ls.kills++
	local reward = info.victim == "tank" ? 1000 : (info.victim == "special" ? 100 : 10)
	if (info.victim == "tank") foreach (p in Survivors()) Pay(p.GetPlayerUserId(), reward)
	else
	{
		local p = info.attacker ? GetPlayerFromUserID(info.attacker) : null
		if (p != null && p.IsSurvivor()) Pay(info.attacker, reward)
	}
}

function ModeTick(dt)
{
	if (ls.phase == "wait") return
	ls.timer -= dt
	if (ls.phase == "break" && ls.timer <= 0) StartWave()
	else if (ls.phase == "wave" && (ls.kills >= ls.quota || ls.timer <= 0))
	{
		foreach (p in Survivors()) Pay(p.GetPlayerUserId(), 100 + 25 * ls.wave)
		Say("Wave " + ls.wave + " held.")
		Break()
	}

	for (local i = ls.barricades.len() - 1; i >= 0; i--)
	{
		local b = ls.barricades[i]
		b.hp -= 10.0 * InfectedNear(b.pos, 90).len() * dt
		if (b.hp <= 0) { Remove(b.ent); ls.barricades.remove(i); Say("A barricade broke.") }
	}
	for (local i = ls.traps.len() - 1; i >= 0; i--)
	{
		local t = ls.traps[i]
		if (t.arm > 0) { t.arm -= dt; continue }
		if (InfectedNear(t.pos, 100).len() == 0) continue
		if (t.kind == "fire") DropFire(t.pos)
		else DropSpit(t.pos)
		ls.traps.remove(i)
	}
}
