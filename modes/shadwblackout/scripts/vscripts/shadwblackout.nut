// Blackout: darkness, generators that attract trouble, noise that draws hordes, and random failures.
// Baked map lighting cannot be switched off from a script: darkness is exposure and fog.
MutationOptions <- {}

IncludeScript("shadw_core", this)

GENERATOR_MODEL <- "models/props_vehicles/floodlight_generator_nolight.mdl"
LIGHT_RADIUS <- 800.0
NOISE_LIMIT <- 100.0
QUIET <- { smg_silenced = true, pistol = true, melee = true }
// Per-map routes opened by full power: [entity name, input]. Fill in from the map you play.
ROUTES <- []

bo <- { gens = [], noise = 0.0, lit = null, fail = 60.0, attract = 25.0, restored = false }

function ModeHelp()
{
	return ["Hold USE at a generator to switch it on or off", "Light draws infected. So does loud gunfire", "!status - generators and noise"]
}

function Lights(on)
{
	if (bo.lit == on) return
	bo.lit = on
	EntFire("env_tonemap_controller", "SetAutoExposureMin", on ? "0.7" : "0.12")
	EntFire("env_tonemap_controller", "SetAutoExposureMax", on ? "1.5" : "0.25")
	EntFire("env_fog_controller", "SetStartDist", on ? "300" : "0")
	EntFire("env_fog_controller", "SetEndDist", on ? "4000" : "650")
	EntFire("env_fog_controller", "SetColor", on ? "90 90 100" : "0 0 0")
	EntFire("env_fog_controller", "SetMaxDensity", on ? "0.5" : "0.97")
}

function Place()
{
	local team = Survivors()
	if (team.len() == 0) return
	for (local i = 0; i < 3; i++)
	{
		local pos = Sites() != null ? Vec(Sites().spots[i % Sites().spots.len()]) : Spot(team[0], 500, 2500)
		bo.gens.append({ pos = pos, on = false, ent = Prop(GENERATOR_MODEL, pos, RandomInt(0, 359), 6) })
	}
	Lights(false)
	Say("The power is out. Three generators are nearby.")
}

function ModeCommand(player, words)
{
	if (words[0] != "status") return
	foreach (i, g in bo.gens) Say("generator " + (i + 1) + " " + (g.on ? "on" : "off") + " " + (Dist(player.GetOrigin(), g.pos) / 52.5).tointeger() + "m")
	Say("noise " + bo.noise.tointeger() + "/" + NOISE_LIMIT.tointeger())
}

function ModeFire(params)
{
	local weapon = "weapon" in params ? params.weapon : ""
	bo.noise += weapon in QUIET ? 0.5 : (weapon.find("shotgun") != null ? 6.0 : 2.0)
}

function ModeTick(dt)
{
	if (bo.gens.len() == 0) { Place(); return }
	local team = Survivors()
	if (team.len() == 0) return

	local powered = [], near_light = false
	foreach (i, g in bo.gens)
	{
		foreach (p in team)
			if (Hold(p, "gen" + i, Dist(p.GetOrigin(), g.pos) < 110 && Using(p), 4.0, dt))
			{
				g.on = !g.on
				Say("Generator " + (i + 1) + (g.on ? " on." : " off."))
			}
		if (g.on)
		{
			powered.append(g)
			if (Near(team, g.pos, LIGHT_RADIUS).len() > 0) near_light = true
		}
	}
	Lights(near_light)

	if (!bo.restored && powered.len() == bo.gens.len())
	{
		bo.restored = true
		EntFire("prop_door_rotating", "Unlock")
		foreach (r in ROUTES) EntFire(r[0], r[1])
		Say("Full power. Locked doors release.")
	}

	bo.noise -= 4.0 * dt
	if (bo.noise < 0) bo.noise = 0.0
	if (bo.noise >= NOISE_LIMIT) { bo.noise = 0.0; Say("Something heard you."); Horde() }

	if (powered.len() > 0)
	{
		bo.attract -= dt * powered.len()
		if (bo.attract <= 0)
		{
			bo.attract = 40.0
			Horde()
			Special(RandomInt(1, 6), team[RandomInt(0, team.len() - 1)])
		}
		bo.fail -= dt
		if (bo.fail <= 0)
		{
			bo.fail = RandomFloat(45.0, 90.0)
			powered[RandomInt(0, powered.len() - 1)].on = false
			Say("Electrical failure.")
		}
	}
}
