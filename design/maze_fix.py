"""Make the Red Spire maze walkable at full resolution (1 block/px).
fix(H, x0, z0): H int array [z][x] of floor heights (layout.fine floored) covering the maze square
whose min corner is world (x0, z0). Returns a fixed copy + stats:
 1. slope limit: passage floor (land, ground-12 .. ground+8, inside the maze ring) is carved DOWN so no
    step between floor cells is more than 1 block (tools/slopelimit, lowers only, never touches walls,
    the centre clearing, the sinkhole or water).
 2. walk flood from outside the maze (tools/flood, |dh| <= 1).
 3. sealed pockets (floor inside the ring that the flood can't reach) are filled up to the surrounding
    wall height, so there is no hidden dark floor where mobs could spawn.
"""
import os, subprocess, tempfile, numpy as np
import layout as L
TOOLS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "tools")

def _bin(name):
    p = os.path.join(TOOLS, name)
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(p + ".c"):
        subprocess.run(["gcc", "-O2", "-o", p, p + ".c"], check=True)
    return p

def fix(H, x0, z0, log=print):
    m = L.SPEC["maze"]; g = m["ground_y"]; Hh, Ww = H.shape
    zz, xx = np.mgrid[0:Hh, 0:Ww]; r = np.hypot(xx + x0 + .5 - m["x"], zz + z0 + .5 - m["z"]); del zz, xx
    H = H.astype(np.int32)
    ring = (r > m["clear_r"]) & (r < m["rmax"])
    work = ring & (H >= g - 12) & (H < g + 8)
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "h.i16")
        np.where(work, H, 30000).astype(np.int16).tofile(f)
        subprocess.run([_bin("slopelimit"), f, str(Ww), str(Hh), "29000"], check=True)
        F = np.fromfile(f, np.int16).reshape(Hh, Ww).astype(np.int32)
        out = np.where(work, F, H); carved = int((H - out).sum())
        seed = (r > m["rmax"] + 40) & (out >= g - 12) & (out < g + 8)
        ss = np.argwhere(seed)[::50]
        np.stack([ss[:, 1], ss[:, 0]], 1).astype(np.int32).tofile(os.path.join(td, "s.i32"))
        out.astype(np.int16).tofile(f)
        subprocess.run([_bin("flood"), f, str(Ww), str(Hh), os.path.join(td, "s.i32"), os.path.join(td, "r.u8")], check=True)
        R = np.fromfile(os.path.join(td, "r.u8"), np.uint8).reshape(Hh, Ww).astype(bool)
    floor = out < g + 8
    clear = (r < m["clear_r"] - 10) & (r > m["sinkhole"]["r"] + 10) & floor
    pocket = floor & ~R & ring
    # fill pockets: grow wall heights inward (max of non-pocket neighbours) until all pockets are set
    P = pocket.copy(); fill = np.where(P, -32768, out)
    while P.any():
        nb = np.maximum.reduce([np.roll(fill, 1, 0), np.roll(fill, -1, 0), np.roll(fill, 1, 1), np.roll(fill, -1, 1)])
        upd = P & (nb > -32768)
        fill[upd] = nb[upd]; P &= ~upd
    out = fill
    st = dict(carved_blocks=carved, pocket_cells=int(pocket.sum()), clearing_cells=int(clear.sum()),
              clearing_reached=int((clear & R).sum()), ring_floor=int((floor & ring).sum()),
              ring_floor_reached=int((floor & ring & R).sum()))
    log("maze_fix:", st)
    return out, st
