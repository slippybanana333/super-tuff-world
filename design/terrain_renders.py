import sys, os, numpy as np; sys.path.insert(0, '/home/user/super-tuff-world/design'); os.chdir('/home/user/super-tuff-world/design')
import layout as L
sys.path.insert(0, '/home/user/super-tuff-world/lib/mesa-town/v2'); sys.path.insert(0, '/home/user/super-tuff-world/lib/mesa-town')
import showcase as S
L.build(); L._colours()
OUT = '/home/user/super-tuff-world/design/out/terrain_v2'
new_detail = L.detail
def old_detail(X, Z, amp, ridge): return 0.6 * L.cfbm(X, Z, 9, 1, 50)
AREAS = [("plains", "Spawn Meadows (plains)", 600, 900, 320), ("forest", "Oakwood (forest)", -2300, 2000, 320),
         ("taiga", "Pine Reach (taiga)", -4300, -4400, 320), ("hills", "Stonewatch Hills (windswept hills)", -400, -3700, 320),
         ("peaks", "Whitefang Range (jagged peaks)", -1000, -7300, 320)]
def render(name, title, cx, cz, half, step, which, sub):
    L.detail = new_detail if which == "new" else old_detail
    xs = np.arange(cx - half, cx + half, step) + .5; zs = np.arange(cz - half, cz + half, step) + .5
    h, b = L.fine(xs, zs)
    vs = step if step > 1 else 1
    y0 = int(h.min()) - 12 if step == 1 else -16
    ymax = int((h.max() - y0) / vs) + 8
    rng = np.random.default_rng(3)
    w, top = L.voxel_world(h, b, step, vs, y0, ymax, rng)
    n = len(xs) - 1
    f = f"{OUT}/{name}_{which}.png"
    S.render(w, f, 0, 0, n, n, az=30, el=35, width=1400, height=900, title=f"{title} - {'NEW' if which == 'new' else 'OLD (v1)'}", sub=sub, haze=0.08)
    print(f, flush=True)
for name, title, cx, cz, half in AREAS:
    for which in ("old", "new"):
        render(name, title, cx, cz, half, 1, which, f"{2*half} x {2*half} blocks at 1:1 (no height exaggeration), centre ({cx}, {cz})")
render("mountains_wide", "Northern mountains, wide view", 500, -6600, 2400, 8, "new", "4800 x 4800 blocks, 1 voxel = 8 blocks wide x 8 tall (true proportions)")
