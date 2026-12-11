"""Render the showcase set -> out/v2/showcase/*.png  (python3 showcase_views.py [name ...])"""
import sys
sys.path[:0] = ['/home/user/mesa-town', '/home/user/mesa-town/v2']
import pipeline, showcase as S
D = "/home/user/mesa-town/out/v2/showcase/"
V = [
 ("01_hero_southeast", dict(x0=30, z0=30, x1=570, z1=570, az=40, el=34, ymin=-4, title="Canyon Cliff City",
   sub="three tiers: slums at the canyon floor, the mid city terrace, the upper city + castle on the plateau")),
 ("02_city_northwest", dict(x0=30, z0=30, x1=570, z1=570, az=220, el=30, ymin=-4, title="Canyon Cliff City - from the north-west",
   sub="the shanty belt wraps the whole cliff; the northern timber district and farms")),
 ("03_castle_keep", dict(x0=238, z0=238, x1=362, z1=368, az=35, el=27, ymin=34, title="The Mayor's Castle",
   sub="keep, cone towers, machicolated curtain wall, water moat + drawbridge")),
 ("04_upper_city", dict(x0=190, z0=300, x1=410, z1=410, az=10, el=30, ymin=30, title="Upper city",
   sub="villas, mansions and gardens inside the inner wall")),
 ("05_main_gate", dict(x0=235, z0=440, x1=365, z1=599, az=25, el=28, ymin=-4, title="The approach",
   sub="canyon pass, slum road, mid-city gatehouse on the cliff")),
 ("06_cathedral", dict(x0=396, z0=240, x1=446, z1=300, az=55, el=26, ymin=14, title="Cathedral of the Sun",
   sub="mid city, east district")),
 ("07_slums_fight_pit", dict(x0=160, z0=60, x1=260, z1=150, az=215, el=34, ymin=-4, title="The slums + fighting pit",
   sub="junk market, sunken sand arena, shanty quarter under the cliff")),
 ("08_mid_west_market", dict(x0=110, z0=190, x1=200, z1=290, az=250, el=30, ymin=12, title="Market square",
   sub="12 stalls and a well in the adobe west district")),
 ("09_mid_north_farms", dict(x0=225, z0=120, x1=380, z1=175, az=200, el=32, ymin=12, title="North district farms",
   sub="water-flush crop field, auto sugar cane, orchard + honey station")),
 ("10_cut_iron_farm", dict(x0=280, z0=115, x1=335, z1=134, az=20, el=22, ymin=-3, ycut=26, title="Cutaway - Mesa Iron Works",
   sub="villager pod + zombie, golem platform, lava blade, collection room, viewing gallery + street stair")),
 ("12_cut_keep_floors", dict(x0=280, z0=280, x1=320, z1=320, az=40, el=40, ymin=34, ycut=52, title="Cutaway - the keep",
   sub="mayor's quarters, library + alchemist, war room, armory, treasury")),
 ("14_cut_trading_hall", dict(x0=280, z0=215, x1=298, z1=233, az=200, el=48, ymin=38, ycut=46, title="Cutaway - Merchants' Trading Hall",
   sub="19 villagers in sealed 1x1 cells, job block + top trapdoor in front, curing booth by the door")),
 ("15_gate_tower_upper", dict(x0=370, z0=285, x1=430, z1=340, az=35, el=24, ymin=14, title="Stair gate tower - upper cliff, east",
   sub="spiral stair from the mid city up to a postern through the inner wall")),
 ("16_gate_tower_outer", dict(x0=450, z0=290, x1=510, z1=350, az=35, el=24, ymin=-4, title="Stair gate tower - outer cliff, east",
   sub="from the slums up to the mid city")),
 ("17_cut_gate_tower", dict(x0=404, z0=304, x1=414, z1=316, az=200, el=35, ymin=18, ycut=40, title="Cutaway - inside a stair gate tower",
   sub="stairs around a lit pillar, doors top and bottom")),
 ("13_cut_guild", dict(x0=356, z0=440, x1=384, z1=486, az=30, el=38, ymin=-5, ycut=-2, title="Cutaway - thieves' guild + smugglers' tunnel",
   sub="under a slum shack; tunnels to the inn cellar (north) and a hidden cave (east)")),
]
c, i, r = pipeline.build_all(); w = c.w
want = sys.argv[1:]
for nm, kw in V:
    if want and not any(x in nm for x in want):
        continue
    S.render(w, D + nm + ".png", width=1600, height=1000, ss=1.5, **kw)
