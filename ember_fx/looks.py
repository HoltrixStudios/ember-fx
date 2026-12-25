"""What makes each look its own. Sizes are for a 20 cm product in metres, distances in product sizes, times in seconds."""

WAYS = {"CIRCLE": ("Circle", "Around the product"), "LAND_ON": ("Land On", "Falls and settles on the product and the floor"),
        "TRAIL": ("Trail", "Left behind by a moving product"), "BURST": ("Burst", "Outward from the product on the Start frame")}
ORDER = ("CIRCLE", "LAND_ON", "TRAIL", "BURST")

# every value here has the same name as an engine input
LOOKS = {
    "SPARKS": dict(label="Sparks", tip="Fast glowing streaks that fall and bounce", ways=("BURST", "TRAIL", "CIRCLE"), icon="LIGHT_SUN",
        piece=.00032, power=.8, amount=340, vary=.6, life=1.25, fade_in=.02, fade_out=.45, drag=1.3, grav=3.4, launch=5.2, lift=.55, span=.16, air=.025, air_rate=1.6, tumble=0, sway=0,
        orbit=3.6, rise=.16, band=.45, streak=.042, bounce=.42, mixing=True, thin=.5, colors=((1, .38, .05), (1, .22, .02), (1, .52, .12)), glow=1,
        CIRCLE=dict(amount=260, streak=.06, fade_in=.08), TRAIL=dict(amount=800, launch=9)),
    "DUST": dict(label="Dust", tip="Fine specks that hang almost still in the light", ways=("CIRCLE", "TRAIL", "BURST"), icon="OUTLINER_OB_POINTCLOUD",
        piece=.00062, power=.8, amount=3000, vary=1.0, life=4.5, fade_in=.9, fade_out=1.3, drag=2.6, grav=.015, launch=2.0, lift=.35, span=.3, air=.09, air_rate=.22, tumble=.35, sway=0,
        orbit=.07, rise=.012, band=1.25, thin=.5, mixing=True, colors=((.95, .85, .70), (1, .93, .82), (.80, .69, .55)),
        BURST=dict(amount=1800, fade_in=.12), TRAIL=dict(amount=5500, fade_in=.12)),
    "SMOKE": dict(label="Smoke", tip="Soft smoke that spreads and thins out", ways=("CIRCLE", "TRAIL", "BURST"), icon="OUTLINER_OB_VOLUME",
        piece=.026, power=1, amount=28, vary=.35, life=3.2, fade_in=.7, fade_out=1.8, drag=2.4, grav=-.06, launch=1.9, lift=.22, span=.2, air=.08, air_rate=.35, tumble=.25, sway=0,
        orbit=.32, rise=.05, band=.55, thin=.5, grow=.8, soft=True, mixing=True, colors=((.95, .96, .98), (.70, .72, .77), (.95, .95, .96)),
        BURST=dict(amount=88, piece=.021, grow=1.8, fade_in=.15, span=.08, fade_out=2.0), TRAIL=dict(amount=44, piece=.021, grow=2.1, life=2.8, launch=4.5, fade_in=.04)),
    "PETALS": dict(label="Petals", tip="Cupped petals that flutter and tumble", ways=("LAND_ON", "CIRCLE", "BURST", "TRAIL"), icon="MOD_PARTICLE_INSTANCE",
        piece=.0098, power=.65, amount=60, vary=.45, life=3.4, fade_in=.3, fade_out=.6, drag=3.2, grav=1.5, launch=4.6, lift=.7, span=.14, sink=.52, sway=.10, sway_rate=3.1, air=.05, air_rate=.5, tumble=1.9,
        orbit=.95, rise=.05, band=.5, settle=True, mixing=True, thin=.02, colors=((.86, .16, .27), (.95, .45, .52), (.98, .80, .80)),
        CIRCLE=dict(amount=44), LAND_ON=dict(amount=95)),
    "SNOW": dict(label="Snow", tip="Light flakes that settle", ways=("LAND_ON", "CIRCLE", "BURST"), icon="FREEZE",
        piece=.0028, power=.8, amount=800, vary=.9, life=3.6, fade_in=.35, fade_out=.8, drag=4.2, grav=1.3, launch=4.4, lift=.6, span=.18, sink=.36, sway=.045, sway_rate=1.5, air=.06, air_rate=.4, tumble=.7,
        orbit=.5, rise=-.03, band=1.1, settle=True, melt=.6, thin=.02, mixing=True, colors=((.97, .985, 1), (1, 1, 1), (.95, .975, 1)),
        LAND_ON=dict(amount=9000, piece=.0024, cover=2.6), BURST=dict(amount=1300)),
    "EMBERS": dict(label="Embers", tip="Glowing flakes that drift up and flicker out", ways=("CIRCLE", "BURST", "TRAIL"), icon="FORCE_TURBULENCE",
        piece=.00092, power=.8, amount=1200, vary=1.0, life=2.7, fade_in=.3, fade_out=.9, drag=2.2, grav=-.75, launch=2.4, lift=.4, span=.35, air=.13, air_rate=.7, tumble=2.6, sway=0,
        orbit=.38, rise=.14, band=.7, thin=.5, mixing=True, colors=((1, .33, .05), (1, .16, .02), (1, .55, .16)), glow=1,
        BURST=dict(amount=1350), TRAIL=dict(amount=1400)),
    "GLITTER": dict(label="Glitter", tip="Tiny foil that catches the light", ways=("CIRCLE", "LAND_ON", "BURST", "TRAIL"), icon="SHADERFX",
        piece=.0011, power=.8, amount=3800, vary=.8, life=3.0, fade_in=.15, fade_out=.8, drag=2.8, grav=1.25, launch=4.4, lift=.55, span=.14, sink=.5, sway=.03, sway_rate=2.6, air=.05, air_rate=.5, tumble=7.5,
        orbit=.8, rise=.05, band=.42, settle=True, thin=.03, colors=((1, .55, .13), (1, .70, .30), (.95, .90, .82)),
        LAND_ON=dict(amount=3500, colors=((1, .50, .09), (1, .64, .20), (1, .78, .42))), BURST=dict(amount=4500), TRAIL=dict(amount=4200)),
    "CONFETTI": dict(label="Confetti", tip="Paper pieces that spin and fall", ways=("BURST", "LAND_ON", "CIRCLE"), icon="MOD_EXPLODE",
        piece=.0066, power=.65, amount=520, vary=.35, life=3.6, fade_in=.12, fade_out=.6, drag=2.7, grav=1.75, launch=6.4, lift=.95, span=.05, sink=.68, sway=.06, sway_rate=4.2, air=.04, air_rate=.7, tumble=8.5,
        orbit=1.0, rise=.03, band=.6, settle=True, thin=.02, colors=((1, .47, .01), (.88, .03, .16), (.02, .20, .72)),
        LAND_ON=dict(amount=420), CIRCLE=dict(amount=240)),
}
NEUTRAL = dict(size=1.0, speed=1.0, spread=1.0, turb=1.0, wind=0.0, wind_dir=0.0, drop=1.2, avoid=True, stay=True, seed=0, glow=1.0, grow=0.0, soft=False, melt=0.0, cover=0.0, veil=0.0, fine=0.0, streak=0.0, bounce=0.0, settle=False, sink=.4, sway_rate=1.0)
SKIP = {"label", "tip", "ways", "icon", "power", "colors", "amount", "piece"} | set(WAYS)
LENGTH = {"CIRCLE": None, "LAND_ON": 5.0, "TRAIL": None, "BURST": 3.0}
LARGER = {"SPARKS": 1.6, "GLITTER": .5, "EMBERS": .35, "DUST": .4}          # so much on a bright set, where light pieces have less to stand out from
MORE = {"EMBERS": .8, "SPARKS": .25}          # and so many more
DEEP_GOLD = ((1, .44, .03), (1, .56, .08), (.98, .68, .24))          # pale gold and silver turn grey in front of a bright wall
GLOWS = ("SPARKS", "EMBERS", "SMOKE")


def values(look, way):
    """Engine values for a look, with the way's own changes on top."""
    a = dict(LOOKS[look])
    a.update(a.get(way, {}))
    out = dict(NEUTRAL)
    out.update({k: v for k, v in a.items() if k not in SKIP})
    out.update({f"color{n + 1}": (*c, 1.0) for n, c in enumerate(a["colors"])})
    out["amount"], out["piece"], out["power"] = a["amount"], a["piece"], a["power"]
    return out
