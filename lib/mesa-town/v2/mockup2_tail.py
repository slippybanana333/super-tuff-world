
for k_ in range(1500):
    x, z = rnd.randrange(5, N - 5), rnd.randrange(5, N - 5)
    if R[x, z] > RM + 50 and w.get(x, g(x, z) + 1, z) == "air" and w.get(x, g(x, z), z).startswith("red_sand") \
            and all(w.get(x + dx, g(x, z) + 1, z + dz) == "air" for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
        for y in range(g(x, z) + 1, g(x, z) + 1 + rnd.randint(1, 3)):
            w.set(x, y, z, "cactus[age=0]")

D = D0
import pickle
np.save(D + ".mock_vol.npy", w.v); pickle.dump(w.pal, open(D + ".mock_pal.pkl", "wb"))
views = sys.argv[1:] or ["all"]
def v(n): return "all" in views or n in views
if v("overview"): Rn.iso(w, 40, 40, 560, 560, D + "ref_overview.png", 2, None, -4, "Canyon Cliff City v2 - whole city (from the south-east)")
if v("castle"):   Rn.iso(w, C - 48, C - 48, C + 52, C + 56, D + "ref_castle.png", 7, None, YU - 8, "Castle - keep, bartizans, machicolated curtain wall, cone towers, moat")
if v("upper"):    Rn.iso(w, C - 105, C - 10, C + 105, C + 115, D + "ref_upper.png", 3, None, YM - 2, "Upper city - villas, mansions, gardens, inner wall + upper gate")
if v("gate"):     Rn.iso(w, C - 45, C + 160, C + 45, C + 225, D + "ref_gate.png", 6, None, -4, "Main gatehouse on the cliff, ramp, outer wall with buttresses")
if v("cathedral"):
    f = next(f for f in P["features"] if f["label"].startswith("Cathedral")); x0, z0, x1, z1 = f["rect"]
    Rn.iso(w, x0 - 14, z0 - 10, x1 + 14, z1 + 12, D + "ref_cathedral.png", 8, None, YM - 2, "Cathedral of the Sun (mid city)")
if v("mid_e"):    Rn.iso(w, C + 100, C - 40, C + 180, C + 60, D + "ref_mid_east.png", 5, None, YM - 2, "Mid city east - stone townhouses + shops")
if v("mid_w"):    Rn.iso(w, C - 182, C - 50, C - 100, C + 50, D + "ref_mid_west.png", 5, None, YM - 2, "Mid city west - adobe pueblo district")
if v("mid_n"):    Rn.iso(w, C - 60, C - 182, C + 40, C - 100, D + "ref_mid_north.png", 5, None, YM - 2, "Mid city north - timber-framed district + farms")
if v("slums"):
    qs = sorted({f.get("quarter") for f in P["features"] if f.get("quarter") is not None}, key=lambda q: abs(q - 45))
    q = qs[0]; qx, qz = round(C + (RM + 20) * math.cos(math.radians(q))), round(C + (RM + 20) * math.sin(math.radians(q)))
    Rn.iso(w, qx - 70, qz - 70, qx + 70, qz + 70, D + "ref_slums.png", 4, None, -4, "Slums - a shanty quarter at the foot of the cliff (south-east)")
print("done")
