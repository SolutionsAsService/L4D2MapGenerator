// Convoy: a truck follows the path the lead survivor walks. Fuel it, guard it, repair it, ride it.
MutationOptions <- {}

IncludeScript("shadw_core", this)

TRUCK_MODEL <- "models/props_vehicles/cara_95sedan.mdl"
WRECK_MODEL <- "models/props_vehicles/cara_82hatchback_wrecked.mdl"
SPEED <- 90.0             // units per second
GOAL <- 5                 // checkpoints to win
SEATS <- { cab = Vector(20, 14, 30), bed = Vector(-50, 0, 40), roof = Vector(-5, 0, 75) }

cv <- { truck = null, pos = null, yaw = 0.0, trail = [], lead = 0, fuel = 60.0, parts = 1, travelled = 0.0, checkpoint = 0,
	fixed = false, spacing = 2000.0,
	health = { engine = 100.0, wheels = 100.0, radiator = 100.0 }, wrecks = [], riders = {}, warned = "" }

function ModeHelp()
{
	return ["!start - spawn the truck; it follows your path", "!lead - make the truck follow you", "!ride cab|bed|roof|off",
		"!status - fuel, parts, damage", "Carry a gas can to the truck and hold USE to refuel",
		"Hold USE at the truck to repair (needs a part). Hold USE at a wreck to strip a part"]
}

function Status()
{
	return "fuel " + cv.fuel.tointeger() + " parts " + cv.parts + " engine " + cv.health.engine.tointeger() + " wheels " +
		cv.health.wheels.tointeger() + " radiator " + cv.health.radiator.tointeger() + " checkpoint " + cv.checkpoint + "/" + GOAL
}

// Fuel and a wreck to strip, somewhere near whoever leads.
function Supplies(player)
{
	Item("weapon_gascan", Spot(player, 500, 1500))
	Item("weapon_gascan", Spot(player, 500, 1500))
	local pos = Spot(player, 600, 1500)
	cv.wrecks.append({ ent = Prop(WRECK_MODEL, pos, RandomInt(0, 359), 6), pos = pos, parts = 1 })
}

function ModeCommand(player, words)
{
	local cmd = words[0], id = player.GetPlayerUserId()
	if (cmd == "start" && cv.truck == null)
	{
		cv.pos = player.GetOrigin()
		cv.truck = Prop(TRUCK_MODEL, cv.pos, player.EyeAngles().y, 6)
		cv.lead = id
		if (Sites() != null)
		{
			// The generator's route: the truck starts at its first point and drives it, whoever leads.
			cv.fixed = true
			foreach (i, p in Sites().route) if (i > 0) cv.trail.append(Vec(p))
			cv.pos = Vec(Sites().route[0])
			cv.truck.SetOrigin(cv.pos)
			local length = 0.0, at = cv.pos
			foreach (p in cv.trail) { length += Dist(at, p); at = p }
			cv.spacing = length / GOAL
		}
		Supplies(player)
		Say("Convoy rolling. Stay close to the truck.")
	}
	else if (cmd == "lead" && cv.truck != null && !cv.fixed) { cv.lead = id; cv.trail.clear(); Say(player.GetPlayerName() + " leads.") }
	else if (cmd == "status") Say(Status())
	else if (cmd == "ride" && cv.truck != null && words.len() > 1)
	{
		if (words[1] == "off") { if (id in cv.riders) delete cv.riders[id] }
		else if (words[1] in SEATS && Dist(player.GetOrigin(), cv.pos) < 200) cv.riders[id] <- words[1]
		else Say("Stand by the truck and pick cab, bed or roof.")
	}
}

function Broken()
{
	foreach (name, hp in cv.health) if (hp <= 0) return name
	return null
}

function Worst()
{
	local worst = null
	foreach (name, hp in cv.health) if (worst == null || hp < cv.health[worst]) worst = name
	return worst
}

function Warn(reason)
{
	if (reason == cv.warned) return
	cv.warned = reason
	if (reason != "") Center("Truck stopped: " + reason)
}

function Drive(dt, team)
{
	local escorts = Near(team, cv.pos, 600).len()
	local broken = Broken()
	if (broken != null) { Warn(broken + " broken"); return }
	if (cv.fuel <= 0) { Warn("out of fuel"); return }
	if (escorts * 2 < team.len()) { Warn("escorts too far"); return }
	if (cv.trail.len() == 0) return
	Warn("")
	local step = SPEED * dt
	while (step > 0 && cv.trail.len() > 0)
	{
		local to = cv.trail[0] - cv.pos
		local len = to.Length()
		if (len <= step) { cv.pos = cv.trail[0]; cv.trail.remove(0) }
		else { cv.pos = cv.pos + to * (step / len); cv.yaw = atan2(to.y, to.x) * 180.0 / 3.14159265 }
		local moved = len < step ? len : step
		step -= moved
		cv.travelled += moved
		cv.fuel -= moved / 150.0
	}
	cv.truck.SetOrigin(cv.pos)
	cv.truck.SetAngles(QAngle(0, cv.yaw, 0))
}

function ModeTick(dt)
{
	if (cv.truck == null) return
	local team = Survivors()
	if (team.len() == 0) return

	local lead = GetPlayerFromUserID(cv.lead)
	if (lead == null || lead.IsDead()) { lead = team[0]; cv.lead = lead.GetPlayerUserId(); if (!cv.fixed) cv.trail.clear() }
	local last = cv.trail.len() > 0 ? cv.trail[cv.trail.len() - 1] : cv.pos
	if (!cv.fixed && Dist(lead.GetOrigin(), last) >= 64 && !(cv.lead in cv.riders)) cv.trail.append(lead.GetOrigin())

	Drive(dt, team)

	if (cv.travelled >= cv.spacing * (cv.checkpoint + 1) - 1.0)
	{
		cv.checkpoint++
		if (cv.checkpoint >= GOAL) { Win("The convoy made it."); return }
		Say("Checkpoint " + cv.checkpoint + "/" + GOAL)
		Supplies(lead)
		Horde()
	}

	local attackers = InfectedNear(cv.pos, 160).len()
	if (attackers > 0)
	{
		local names = ["engine", "wheels", "radiator"]
		local hit = names[RandomInt(0, 2)]
		cv.health[hit] -= 3.0 * attackers * dt
		if (cv.health[hit] < 0) cv.health[hit] = 0.0
	}

	foreach (p in team)
	{
		local at_truck = Dist(p.GetOrigin(), cv.pos) < 150
		local can = Holding(p, "weapon_gascan")
		if (Hold(p, "fuel", at_truck && can && Using(p), 2.0, dt))
		{
			Remove(p.GetActiveWeapon())
			cv.fuel = cv.fuel + 35 > 100 ? 100.0 : cv.fuel + 35
			Say("Refuelled: " + cv.fuel.tointeger())
		}
		local worst = Worst()
		if (Hold(p, "repair", at_truck && !can && Using(p) && cv.health[worst] < 100 && cv.parts > 0, 4.0, dt))
		{
			cv.parts--
			cv.health[worst] = 100.0
			Say(worst + " repaired. Parts left " + cv.parts)
		}
		foreach (i, w in cv.wrecks)
		{
			if (Hold(p, "wreck" + i, w.parts > 0 && Dist(p.GetOrigin(), w.pos) < 120 && Using(p), 4.0, dt))
			{
				w.parts--
				cv.parts++
				Say("Part salvaged. Parts " + cv.parts)
			}
		}
	}

	local gone = []
	foreach (id, seat in cv.riders)
	{
		local p = GetPlayerFromUserID(id)
		if (p == null || p.IsDead() || p.IsIncapacitated() || p.IsDominatedBySpecialInfected()) { gone.append(id); continue }
		local o = SEATS[seat], f = QAngle(0, cv.yaw, 0).Forward(), l = Vector(-f.y, f.x, 0)
		p.SetOrigin(cv.pos + f * o.x + l * o.y + Vector(0, 0, o.z))
		p.SetVelocity(Vector(0, 0, 0))
	}
	foreach (id in gone) delete cv.riders[id]
}
