// Extraction: find the sites, switch things on, hold out, leave.
MutationOptions <- {}

IncludeScript("shadw_core", this)

GENERATOR_MODEL <- "models/props_vehicles/floodlight_generator_nolight.mdl"
RADIO_MODEL <- "models/props_unique/generator_switch_01.mdl"
CACHE_MODEL <- "models/props_junk/wood_crate001a.mdl"
HOLD_SECONDS <- 90.0
BOARD_SECONDS <- 30.0
METHODS <- [
	{ name = "Helicopter", tasks = ["generator", "radio"] },
	{ name = "Military convoy", tasks = ["radio", "radio"] },
	{ name = "Rescue boat", tasks = ["generator", "generator"] }
]
LOOT <- ["first_aid_kit", "pain_pills", "pipe_bomb", "molotov", "upgradepack_explosive", "rifle_desert"]

ex <- { phase = "wait", method = null, site = null, tasks = [], caches = [], timer = 0.0, mob = 0.0 }

function ModeHelp() { return ["!start - call for a way out", "!status - what is left, and how far", "Hold USE at a marker to work it"] }

function Where(player, pos) { return (Dist(player.GetOrigin(), pos) / 52.5).tointeger() + "m" }

function ModeCommand(player, words)
{
	local cmd = words[0]
	if (cmd == "start" && ex.phase == "wait")
	{
		ex.method = METHODS[RandomInt(0, METHODS.len() - 1)]
		local s = Sites()
		ex.site = s != null ? Vec(s.finale) : Spot(player, 1500, 3000)
		foreach (i, kind in ex.method.tasks)
		{
			local pos = s != null ? Vec(s.spots[i % s.spots.len()]) : Spot(player, 700, 2500)
			ex.tasks.append({ kind = kind, pos = pos, done = false, ent = Prop(kind == "generator" ? GENERATOR_MODEL : RADIO_MODEL, pos, RandomInt(0, 359), 6) })
		}
		for (local i = 0; i < 2; i++)
		{
			local pos = s != null ? Vec(s.spots[(i + 2) % s.spots.len()]) : Spot(player, 500, 2500)
			ex.caches.append({ pos = pos, done = false, ent = Prop(CACHE_MODEL, pos, 0, 6) })
		}
		ex.phase = "tasks"
		Say(ex.method.name + " extraction. Activate " + ex.tasks.len() + " sites. 2 supply caches are optional.")
	}
	else if (cmd == "status" && ex.phase != "wait")
	{
		foreach (t in ex.tasks) if (!t.done) Say(t.kind + " " + Where(player, t.pos))
		foreach (c in ex.caches) if (!c.done) Say("cache (optional) " + Where(player, c.pos))
		if (ex.phase != "tasks") Say("extraction point " + Where(player, ex.site) + ", " + ex.timer.tointeger() + "s")
	}
}

function ModeTick(dt)
{
	if (ex.phase == "wait") return
	local team = Survivors()
	if (team.len() == 0) return

	foreach (i, c in ex.caches)
		foreach (p in team)
			if (Hold(p, "cache" + i, !c.done && Dist(p.GetOrigin(), c.pos) < 110 && Using(p), 3.0, dt))
			{
				c.done = true
				for (local n = 0; n < 2; n++) Item("weapon_" + LOOT[RandomInt(0, LOOT.len() - 1)] + "_spawn", c.pos)
				Say("Cache opened.")
			}

	if (ex.phase == "tasks")
	{
		local left = 0
		foreach (i, t in ex.tasks)
		{
			foreach (p in team)
				if (Hold(p, "task" + i, !t.done && Dist(p.GetOrigin(), t.pos) < 110 && Using(p), 6.0, dt))
				{
					t.done = true
					Say(t.kind + " online.")
					Horde()
				}
			if (!t.done) left++
		}
		if (left == 0)
		{
			ex.phase = "hold"
			ex.timer = HOLD_SECONDS
			ex.mob = 0.0
			Prop(GENERATOR_MODEL, ex.site, 0, 0)
			Say(ex.method.name + " inbound. Survive " + HOLD_SECONDS.tointeger() + "s. !status for the extraction point.")
		}
		return
	}

	ex.timer -= dt
	ex.mob -= dt
	if (ex.mob <= 0)
	{
		ex.mob = 30.0
		Horde()
		Special(RandomInt(1, 6), team[RandomInt(0, team.len() - 1)])
	}
	if (ex.phase == "hold" && ex.timer <= 0)
	{
		ex.phase = "board"
		ex.timer = BOARD_SECONDS
		Center(ex.method.name + " is here. Everyone to the extraction point!")
	}
	else if (ex.phase == "board")
	{
		if (Near(team, ex.site, 250).len() == team.len()) Win(ex.method.name + " away. You got out.")
		else if (ex.timer <= 0)
		{
			ex.phase = "hold"
			ex.timer = HOLD_SECONDS / 2
			Say(ex.method.name + " left without you. Hold for the next pass.")
		}
	}
}
