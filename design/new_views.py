"""3D renders of the session-4 changes, read back from stamped test worlds (python3 new_views.py <city_world> <maze_world> [names])
 - city_edge: the city + its blend ring, read from a stamped world (stand-in terrain unless it is the real Actions world)
 - maze_floor: a maze section with the rolling passage floor
 - trial_*: the vanilla trial chamber under the keep (whole + the rigged room cut-away)"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "lib", "mesa-town"), os.path.join(HERE, "..", "lib", "mesa-town", "v2")]
import anvil as A, vanilla_stamp as V
from mc import World
import showcase as S
OUT = os.path.join(HERE, "out", "views_v2"); os.makedirs(OUT, exist_ok=True)

def read_area(folder, x0, z0, x1, z1, y0, y1, step=1):
    """anvil world -> mc.World (local 0,0 = (x0, z0)); step > 1 samples every step-th column and block (wide views)"""
    Wd = A.AnvilWorld(folder)
    nx, nz = (x1 - x0) // step, (z1 - z0) // step
    w = World(nx, nz, y0 // step, y1 // step)
    for cx in range(x0 >> 4, (x1 - 1 >> 4) + 1):
        for cz in range(z0 >> 4, (z1 - 1 >> 4) + 1):
            r = Wd.region(cx >> 5, cz >> 5)
            c = r.get(cx & 31, cz & 31) if r else None
            if c is None: continue
            pal, look, arr = V.chunk_arrays(c)                       # [y+64, z, x]
            ids = np.array([w.id(p if p != "cave_air" else "air") for p in pal], np.uint16)
            for lz in range(16):
                gz = cz * 16 + lz
                if gz < z0 or gz >= z1 or (gz - z0) % step: continue
                for lx in range(16):
                    gx = cx * 16 + lx
                    if gx < x0 or gx >= x1 or (gx - x0) % step: continue
                    col = ids[arr[y0 + 64:y1 + 64 + 1:step, lz, lx]]
                    w.v[(gx - x0) // step, :len(col), (gz - z0) // step] = col[:w.H]
    return w

def from_virtual(vv, box, fill="tuff"):
    x0, y0, z0, x1, y1, z1 = box
    w = World(x1 - x0 + 1, z1 - z0 + 1, y0, y1)
    w.v[:] = w.id(fill)
    for (x, y, z), s in vv.sets.items():
        if x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1:
            w.v[x - x0, y - y0, z - z0] = w.id(s)
    return w

if __name__ == "__main__":
    cityw, mazew = sys.argv[1], sys.argv[2]; want = sys.argv[3:]
    go = lambda n: not want or any(x in n for x in want)
    if go("city_edge"):
        w = read_area(cityw, 4640, 4300, 5630, 5300, 40, 200, step=2)
        S.render(w, f"{OUT}/01_city_edge.png", 0, 0, w.W - 1, w.L - 1, az=35, el=38, ymin=w.ymin, haze=0.1,
                 title="Canyon Cliff City - new edge", sub="only the city is pasted; the land around it blends in over ~110 blocks "
                 "(TEST WORLD: green hills stand in for the real badlands)")
    if go("maze_floor"):
        w = read_area(mazew, 7250, 6250, 7550, 6560, 50, 300)
        S.render(w, f"{OUT}/02_maze_floor.png", 0, 0, w.W - 1, w.L - 1, az=30, el=40, ymin=w.ymin, haze=0.12,
                 title="Red Spire Maze - rolling passage floor", sub="low dunes and dips (+-5 blocks) between the spire walls")
    if go("trial"):
        import castle_trials as T
        vv, info = T.choose(log=lambda *a: None)
        bx = info["box"]
        w = from_virtual(vv, (bx[0] - 2, bx[1] - 8, bx[2] - 2, bx[3] + 2, bx[4] + 2, bx[5] + 2), fill="air")
        S.render(w, f"{OUT}/03_trial_chamber.png", 0, 0, w.W - 1, w.L - 1, az=40, el=45, ymin=w.ymin, ycut=-14, haze=0.05,
                 title="Trial chamber under the keep (cut-away)", sub=f"real vanilla layout from the game's own pieces, {info['spawners']} trial spawners, {info['vaults']} vaults")
        (sx, sy, sz), cfg, ncell, (cx0, cx1, cz0, cz1, cf) = info["rigs"][0]
        x0, z0 = sx - 10 - (bx[0] - 2), sz - 10 - (bx[2] - 2)
        w = from_virtual(vv, (bx[0] - 2, bx[1] - 8, bx[2] - 2, bx[3] + 2, bx[4] + 2, bx[5] + 2))
        S.render(w, f"{OUT}/04_trial_farm_room.png", x0, z0, x0 + 20, z0 + 22, az=210, el=40, ymin=cf - 2, ycut=sy - 2, haze=0.02,
                 title="Hidden farm room (cut just under the floor)", sub="slab floor over hoppers -> drop -> double chest in the cellar; trapdoor + ladder down")
    for f in sorted(os.listdir(OUT)): print(os.path.join(OUT, f))
