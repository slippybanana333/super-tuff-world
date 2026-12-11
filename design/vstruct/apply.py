"""World stage: build every planned vanilla structure (design/out/vstruct_plan.json) into the Anvil world.

python3 design/vstruct/apply.py <world folder> [--only id,id] [--limit N]
Resumable: a structure whose start is already in its chunk's "structures.starts" is skipped.
Works region by region (sorted), flushing + dropping caches after each so memory stays bounded."""
import os, sys, json, time, collections, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import anvil as A
import core, plan
SEED = plan.SEED

def builder(sid):
    s = sid.replace("minecraft:", "")
    if s == "stronghold":
        import stronghold; return lambda cv, e: stronghold.place(cv, SEED, e["cx"], e["cz"])
    if s in ("mineshaft", "mineshaft_mesa"):
        import mineshaft; t = "mesa" if s.endswith("mesa") else "normal"
        return lambda cv, e: mineshaft.place(cv, SEED, e["cx"], e["cz"], t, s)
    if s in ("desert_pyramid", "jungle_pyramid", "swamp_hut"):
        import temples; return lambda cv, e: temples.build(cv, SEED, e["cx"], e["cz"], s)
    if s == "igloo":
        import templ; return lambda cv, e: templ.igloo(cv, SEED, e["cx"], e["cz"], e.get("biome"))
    if s.startswith("shipwreck"):
        import templ; return lambda cv, e: templ.shipwreck(cv, SEED, e["cx"], e["cz"], s.endswith("beached"))
    if s.startswith("ruined_portal"):
        import templ; return lambda cv, e: templ.ruined_portal(cv, SEED, e["cx"], e["cz"], s, e.get("biome", "plains"))
    if s.startswith("ocean_ruin"):
        import templ; return lambda cv, e: templ.ocean_ruin(cv, SEED, e["cx"], e["cz"], s)
    if s == "buried_treasure":
        import templ; return lambda cv, e: templ.buried_treasure(cv, SEED, e["cx"], e["cz"])
    if s == "monument":
        import monument; return lambda cv, e: monument.place(cv, SEED, e["cx"], e["cz"])
    if s == "mansion":
        import mansion; return lambda cv, e: mansion.place(cv, SEED, e["cx"], e["cz"])
    import jigsaw
    def jig(cv, e):
        ps = jigsaw.layout(cv, sid, SEED, e["cx"], e["cz"])
        if ps:
            return jigsaw.place(cv, sid, SEED, e["cx"], e["cz"], ps)
    return jig

# underground first, like vanilla's generation steps (surface structures then sit on any carved ground correctly)
ORDER = ["stronghold", "mineshaft", "mineshaft_mesa", "trial_chambers", "buried_treasure", "monument", "ocean_ruin_cold",
         "ocean_ruin_warm", "shipwreck", "shipwreck_beached", "trail_ruins"]
def rank(e):
    s = e["id"].replace("minecraft:", "")
    return ORDER.index(s) if s in ORDER else len(ORDER)

def has_start(W, e):
    c = W.chunk(e["cx"], e["cz"], create=False)
    return c is not None and e["id"] in c.get("structures", {}).get("starts", {})

def main():
    world = sys.argv[1]
    only = None; limit = None
    if "--only" in sys.argv:
        only = set("minecraft:" + s.replace("minecraft:", "") for s in sys.argv[sys.argv.index("--only") + 1].split(","))
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    P = json.load(open(os.path.join(HERE, "..", "out", "vstruct_plan.json")))
    P = [e for e in P if not e["protected"] and (only is None or e["id"] in only)]
    if "--regions" in sys.argv:   # rx0,rz0,rx1,rz1 (start chunk's region, inclusive) - for tests
        a, b, c, d = map(int, sys.argv[sys.argv.index("--regions") + 1].split(","))
        P = [e for e in P if a <= e["cx"] >> 5 <= c and b <= e["cz"] >> 5 <= d]
    if limit:
        P = P[:limit]
    W = A.AnvilWorld(world); cv = core.Canvas(W)
    groups = collections.defaultdict(list)
    for e in P:
        groups[(rank(e), e["cz"] >> 5, e["cx"] >> 5)].append(e)
    B = {}; stats = collections.Counter(); fails = collections.Counter(); t0 = time.time()
    log = open(os.path.join(world, "..", "vstruct_apply.log"), "a")
    for gi, key in enumerate(sorted(groups)):
        for e in groups[key]:
            if has_start(W, e):
                stats["skip"] += 1; continue
            try:
                f = B.get(e["id"]) or B.setdefault(e["id"], builder(e["id"]))
                f(cv, e); stats[e["id"]] += 1
            except Exception as ex:
                fails[e["id"]] += 1
                log.write(f"FAIL {e} {ex!r}\n{traceback.format_exc()}\n"); log.flush()
        cv.release()
        if gi % 10 == 0 or gi == len(groups) - 1:
            msg = f"{time.time() - t0:7.0f}s group {gi + 1}/{len(groups)} built {sum(v for k, v in stats.items() if k != 'skip')} skip {stats['skip']} fail {sum(fails.values())}"
            print(msg, flush=True); log.write(msg + "\n"); log.flush()
    print("built", dict(stats)); print("failed", dict(fails))
    log.write(f"DONE built {dict(stats)} failed {dict(fails)}\n"); log.close()

if __name__ == "__main__":
    main()
