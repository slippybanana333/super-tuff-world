"""Full v2 build: city exteriors -> features (farms, pit, guild, tunnels) -> interiors -> access fixes.
build_all() returns (city, info, rooms). Used by checks2.py and export2.py."""
import sys
sys.path.insert(0, "/home/user/mesa-town"); sys.path.insert(0, "/home/user/mesa-town/v2")
from mc import name, is_full

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
FIXES = []

def _solid(b):
    n = name(b)
    return b != "air" and not n.endswith(("_door", "ladder")) and "trapdoor" not in n and "water" not in n and "lava" not in n

def connect_rooms(w, rooms, compute_reach, rounds=6):
    """rooms that the walk-flood from the gate can't reach get a door through the thinnest wall
    (1 or 2 blocks) toward a reachable cell at the same feet height."""
    for _ in range(rounds):
        reach, _s = compute_reach(w)
        ymin = w.ymin
        bad = []
        for (b, r) in rooms:
            cs = set(r.free) | ({r.anchor} if r.anchor else set())
            if cs and not any(reach[x, r.y - ymin, z] for (x, z) in cs):
                bad.append((b, r, cs))
        if not bad:
            return 0
        done = 0
        for (b, r, cs) in bad:
            y = r.y
            if any(reach[x, y - ymin, z] for (x, z) in cs):
                continue                      # fixed by an earlier carve this round
            best = None
            for (x, z) in sorted(cs):
                for d, (dx, dz) in DIRS.items():
                    for thick in (1, 2):
                        wall = [(x + dx * k, z + dz * k) for k in range(1, thick + 1)]
                        ox, oz = x + dx * (thick + 1), z + dz * (thick + 1)
                        if any((wx, wz) in cs for (wx, wz) in wall):
                            break
                        if not all(_solid(w.get(wx, y, wz)) and _solid(w.get(wx, y + 1, wz)) and
                                   name(w.get(wx, y, wz)) not in ("chest", "barrel", "bed") and "_bed" not in w.get(wx, y, wz)
                                   for (wx, wz) in wall):
                            break
                        if not (0 <= ox < w.W and 0 <= oz < w.L) or not reach[ox, y - ymin, oz]:
                            continue
                        if not all(_solid(w.get(wx, y - 1, wz)) for (wx, wz) in wall):
                            continue
                        best = (thick, x, z, d, wall); break
                    if best and best[0] == 1:
                        break
                if best and best[0] == 1:
                    break
            if not best:
                continue
            thick, x, z, d, wall = best
            for i, (wx, wz) in enumerate(wall):
                if i == 0:
                    w.set(wx, y, wz, f"spruce_door[facing={OPP[d]},half=lower,hinge=left,open=false,powered=false]")
                    w.set(wx, y + 1, wz, f"spruce_door[facing={OPP[d]},half=upper,hinge=left,open=false,powered=false]")
                else:
                    w.set(wx, y, wz, "air"); w.set(wx, y + 1, wz, "air")
            FIXES.append((b.get("label"), r.kind, (x, y, z), d, thick))
            done += 1
        if not done:
            return len(bad)
    return -1

def build_all():
    import city, features as FE, cityint as CI, checks2 as C2
    info = FE.build(city.w, city)
    rooms = CI.build(city.w, city.BLD)
    left = connect_rooms(city.w, rooms, C2.compute_reach)
    CI.STATS["access_doors"] = len(FIXES); CI.STATS["still_unreachable_after_fix"] = left
    return city, info, rooms
