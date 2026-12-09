"""Canyon Cliff City v2 - site plan solver. Places every footprint (collision-checked) and draws the plan.
The placements are saved to plan.json and become the input of the real build."""
import math, json, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

rnd = random.Random(21)
N = 600; C = N // 2
# tiers (radii) and heights
R_UP, Y_UP = 104, 42          # upper plateau edge
R_MID, Y_MID = 182, 20        # mid terrace edge (outer wall stands on this cliff edge)
R_SLUM = 252                  # slum flats end, wild mesa beyond
CASTLE = 31                   # curtain wall half-size (62x62)
MOAT = (33, 37)
X, Z = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
R = np.hypot(X - C, Z - C)
occ = np.zeros((N, N), np.uint8)   # 0 free, 1 road, 2 wall, 3 building, 4 plaza/farm, 5 castle
feat = []                          # (kind, label, rect, extra)

def fill(mask, v):
    occ[mask & (occ == 0)] = v

def free(x0, z0, x1, z1, m=0):
    x0 -= m; z0 -= m; x1 += m; z1 += m
    if x0 < 2 or z0 < 2 or x1 >= N - 2 or z1 >= N - 2:
        return False
    return not occ[x0:x1 + 1, z0:z1 + 1].any()

def put(kind, label, rect, v=3, **extra):
    x0, z0, x1, z1 = rect
    occ[x0:x1 + 1, z0:z1 + 1] = v
    feat.append(dict(kind=kind, label=label, rect=list(map(int, rect)), **extra))

def polar(a, r):
    return C + r * math.cos(math.radians(a)), C + r * math.sin(math.radians(a))

def tier_of(x, z):
    r = math.hypot(x - C, z - C)
    return "upper" if r < R_UP else "mid" if r < R_MID else "slum" if r < R_SLUM else "wild"

# ---------------------------------------------------------------- castle (reserved square + moat)
occ[C - MOAT[1]:C + MOAT[1] + 1, C - MOAT[1]:C + MOAT[1] + 1] = 5
put("castle", "Castle", (C - CASTLE, C - CASTLE, C + CASTLE, C + CASTLE), 5)

# ---------------------------------------------------------------- roads
fill((R >= 57) & (R <= 61), 1)                                 # upper ring road
fill((abs(X - C) <= 3) & (Z > C + MOAT[1]) & (Z < N), 1)       # main avenue south (castle -> map edge)
fill((R >= 140) & (R <= 144), 1)                               # mid ring road
for ang in (0, 90, 180):                                       # mid radial streets (N, W, E)
    m = (R > R_UP + 2) & (R < R_MID - 6)
    if ang == 0:   m &= (abs(Z - C) <= 3) & (X > C)
    if ang == 180: m &= (abs(Z - C) <= 3) & (X < C)
    if ang == 90:  m &= (abs(X - C) <= 3) & (Z < C)
    fill(m, 1)
fill((R >= 214) & (R <= 216), 1)                               # slum mud alley ring
# walls (ring bands)
fill((R >= R_UP - 5) & (R <= R_UP - 2), 2)                     # inner wall on the upper cliff edge
fill((R >= R_MID - 5) & (R <= R_MID - 2), 2)                   # outer wall on the mid cliff edge
# ramps (switchbacks on the cliff faces, south side) + gates
def ramp(r_edge, label):
    # zig-zag ramp hugging the cliff below r_edge, two flights east then west, joining the avenue
    z = C + r_edge
    f1 = (C + 4, z, C + 24, z + 4); f2 = (C - 24, z + 5, C - 4, z + 9)
    put("ramp", label + " ramp (flight 1)", f1, 1); put("ramp", label + " ramp (flight 2)", f2, 1)
ramp(R_UP, "Upper"); ramp(R_MID, "Main")
put("gate", "Main Gatehouse", (C - 9, C + R_MID - 9, C + 9, C + R_MID - 1), 2)
put("gate", "Upper Gate", (C - 7, C + R_UP - 7, C + 7, C + R_UP - 1), 2)
put("gate", "Castle Gatehouse + drawbridge", (C - 7, C + CASTLE - 2, C + 7, C + MOAT[1] + 1), 5)
# wall towers
for ang in range(0, 360, 30):
    if ang == 90: continue
    x, z = polar(ang, R_MID - 3.5); put("tower", "Outer wall tower", (round(x) - 4, round(z) - 4, round(x) + 4, round(z) + 4), 2)
for ang in range(0, 360, 45):
    if ang == 90: continue
    x, z = polar(ang, R_UP - 3.5); put("tower", "Inner wall tower", (round(x) - 3, round(z) - 3, round(x) + 3, round(z) + 3), 2)

# ---------------------------------------------------------------- helpers: street distance + front side
def street_dist():
    road = occ == 1
    dist = np.full((N, N), 99, np.int16); dist[road] = 0
    cur = road.copy()
    for k in range(1, 13):
        nxt = cur.copy()
        nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]; nxt[:, 1:] |= cur[:, :-1]; nxt[:, :-1] |= cur[:, 1:]
        dist[nxt & ~cur] = k; cur = nxt
    return dist
def front_of(rect, dist):
    x0, z0, x1, z1 = rect; best = None
    for side, cells in (("north", [(x, z0 - k) for x in range(x0, x1 + 1) for k in range(1, 7)]),
                        ("south", [(x, z1 + k) for x in range(x0, x1 + 1) for k in range(1, 7)]),
                        ("west", [(x0 - k, z) for z in range(z0, z1 + 1) for k in range(1, 7)]),
                        ("east", [(x1 + k, z) for z in range(z0, z1 + 1) for k in range(1, 7)])):
        n = sum(1 for (x, z) in cells if 0 <= x < N and 0 <= z < N and occ[x, z] == 1)
        if best is None or n > best[0]:
            best = (n, side)
    return best[1] if best[0] > 0 else None
def toward_centre(rect):
    x0, z0, x1, z1 = rect; vx, vz = C - (x0 + x1) / 2, C - (z0 + z1) / 2
    return ("east" if vx > 0 else "west") if abs(vx) > abs(vz) else ("south" if vz > 0 else "north")
def in_band(rect, r0, r1):
    x0, z0, x1, z1 = rect
    return all(r0 < math.hypot(cx - C, cz - C) < r1 for cx, cz in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)))

# ---------------------------------------------------------------- upper city: villas + gardens
VSTYLE = ["courtyard villa", "terraced villa", "tower villa", "manor (hip roof)", "manor (gable roof)", "palazzo with loggia"]
villas = 0
for k in range(26):
    if villas >= 22: break
    a = 90 + 360 * (k + 0.5) / 22
    if abs((a - 90 + 180) % 360 - 180) < 8:
        continue
    done = False
    for r in (76, 80, 72, 84):
        for s in (15, 14, 13, 12, 11):
            x, z = polar(a, r); sw = s; sd = s - rnd.choice((0, 1, 2))
            x0, z0 = round(x - sw / 2), round(z - sd / 2); rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
            if in_band(rect, 0, R_UP - 8) and free(*rect, m=2):
                put("villa", VSTYLE[villas % len(VSTYLE)], rect, tier="upper", front=toward_centre(rect)); villas += 1; done = True; break
        if done: break
for ang in (45, 135, 225, 315):
    x, z = polar(ang, 66)
    rect = (round(x) - 3, round(z) - 3, round(x) + 3, round(z) + 3)
    if free(*rect): put("plaza", "Fountain garden", rect, 4)
# second ring of smaller town mansions in the gaps (r 63..94)
for k in range(4000):
    if villas >= 30: break
    a = rnd.uniform(0, 360); r = rnd.uniform(63, 94)
    if abs((a - 90 + 180) % 360 - 180) < 7: continue
    sw, sd = rnd.randint(9, 12), rnd.randint(9, 11)
    x, z = polar(a, r); x0, z0 = round(x - sw / 2), round(z - sd / 2); rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
    if in_band(rect, 40, R_UP - 7) and free(*rect, m=3):
        put("villa", rnd.choice(["town mansion", "town mansion", "palazzo with loggia", "tower villa"]), rect, tier="upper",
            front=toward_centre(rect)); villas += 1

# ---------------------------------------------------------------- mid city specials (placed before the lanes)
specials = [("church", "Cathedral of the Sun", 19, 33, 340, 124),
            ("market", "Market square (12 stalls + well)", 22, 18, 205, 160),
            ("farm", "Farms (wheat/carrots/potatoes)", 22, 13, 252, 165),
            ("farm", "Orchard + beehives", 20, 13, 290, 165),
            ("plaza", "Barracks + training yard", 20, 14, 112, 162),
            ("plaza", "Inn + stables", 18, 14, 68, 162),
            ("hall", "Guild hall", 16, 14, 160, 122),
            ("hall", "Bathhouse", 14, 12, 30, 122)]
for kind, label, sw, sd, ang, r in specials:
    for dr, da in [(dr, da) for da in (0, -6, 6, -12, 12, -18, 18) for dr in (0, -4, 4, -8, 8, -14, 14)]:
        x, z = polar(ang + da, r + dr); x0, z0 = round(x - sw / 2), round(z - sd / 2)
        rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
        if in_band(rect, R_UP + 3, R_MID - 7) and free(*rect, m=2):
            put(kind, label, rect, 4 if kind in ("market", "farm") else 3, tier="mid"); break
    else:
        print("could not place", label)
# back lanes: two more rings + radial lanes every 30 degrees
fill(((R >= 121) & (R <= 122.5)) | ((R >= 162) & (R <= 163.5)), 1)
for ang in range(15, 360, 30):
    t = np.radians(ang)
    dperp = np.abs(-(X - C) * np.sin(t) + (Z - C) * np.cos(t)); along = (X - C) * np.cos(t) + (Z - C) * np.sin(t)
    fill((dperp <= 1.0) & (along > R_UP + 1) & (along < R_MID - 6), 1)
for f in feat:     # specials get their front from the streets
    if f.get("tier") == "mid" and "front" not in f:
        f["front"] = front_of(f["rect"], None) or toward_centre(f["rect"])
dist = street_dist()

# ---------------------------------------------------------------- mid city infill: every street frontage gets buildings
SHOPS = ["smithy", "bakery", "tavern", "apothecary", "tailor", "mapmaker", "mason", "butcher", "library", "general store",
         "potter", "glassblower", "weaver", "cobbler", "carpenter", "jeweller", "spice merchant", "candlemaker",
         "tannery", "bookbinder", "cooper", "herbalist", "bank", "guard post", "cartwright", "dyer"]
def district(x, z):     # neighbourhood character by direction
    a = math.degrees(math.atan2(z - C, x - C)) % 360
    return "adobe" if 135 <= a < 225 else "timber" if 225 <= a < 315 else "townhouse" if (a >= 315 or a < 45) else "mixed"
mids = 0; shop_i = 0
cand = [(int(x), int(z)) for x, z in zip(*np.nonzero((dist >= 6) & (dist <= 8) & (R > R_UP + 6) & (R < R_MID - 9)))]
rnd.shuffle(cand)
cand.sort(key=lambda c: dist[c])
for passno, (cands, m) in enumerate(((cand, 2), (None, 2), ("any", 2))):
    if cands is None or cands == "any":
        lo, hi = (8, 12) if cands is None else (4, 99)
        cands = [(int(x), int(z)) for x, z in zip(*np.nonzero((dist >= lo) & (dist <= hi) & (R > R_UP + 6) & (R < R_MID - 9)))]
        rnd.shuffle(cands)
    for (cx_, cz_) in cands:
        if occ[cx_, cz_]: continue
        for sw, sd in ((rnd.randint(10, 15), rnd.randint(9, 14)), (rnd.randint(8, 11), rnd.randint(8, 10)), (7, 7)):
            x0, z0 = cx_ - sw // 2, cz_ - sd // 2; rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
            if not (in_band(rect, R_UP + 4, R_MID - 8) and free(*rect, m=m)):
                continue
            fr = front_of(rect, dist)
            if fr is None: fr = toward_centre(rect)
            st = district(cx_, cz_)
            if st == "mixed": st = rnd.choice(["adobe", "timber", "townhouse"])
            if passno == 0 and rnd.random() < 0.38:
                t = SHOPS[shop_i % len(SHOPS)]; shop_i += 1; floors = rnd.choice([2, 2, 3])
            else:
                t = "house"; floors = rnd.choice([1, 2, 2, 2, 3, 3])
            roof = "flat" if st == "adobe" else rnd.choice(["gable", "gable", "hip"]) if st == "timber" else rnd.choice(["hip", "flat", "gable"])
            put("mid", t, rect, tier="mid", style=st, floors=floors, roof=roof, front=fr, shop=t != "house"); mids += 1
            break

# ---------------------------------------------------------------- slums: quarters, then organic growth around them
SLUM_TYPES = ["shack", "shack", "shack", "stilt shack", "two-room shack", "shack with yard", "shack", "patchwork shack"]
slums = 0
quarters = [360 * (q + 0.5) / 22 + rnd.uniform(-3, 3) for q in range(22)]
quarters = [q for q in quarters if abs((q - 90 + 180) % 360 - 180) > 10]
def shack(rect, t, q=None):
    global slums
    put("slum", t, rect, tier="slum", quarter=q, front=rnd.choice(["north", "south", "east", "west"])); slums += 1
for q in quarters:
    placed = 0
    for k in range(600):
        if placed >= 10: break
        a = q + rnd.uniform(-5, 5); r = rnd.uniform(R_MID + 8, R_MID + 30)
        t = rnd.choice(SLUM_TYPES); sw, sd = rnd.randint(5, 8), rnd.randint(5, 7)
        if t == "two-room shack": sw += 3
        x, z = polar(a, r); x0, z0 = round(x - sw / 2), round(z - sd / 2); rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
        if free(*rect, m=1):
            shack(rect, t, round(q)); placed += 1
# special slum buildings
for kind, label, sw, sd in (("church", "Slum chapel", 9, 13), ("market", "Junk market", 14, 10), ("hall", "Soup kitchen", 10, 8)):
    for k in range(800):
        q = rnd.choice(quarters); a = q + rnd.uniform(-9, 9); r = rnd.uniform(R_MID + 12, R_MID + 34)
        x, z = polar(a, r); x0, z0 = round(x - sw / 2), round(z - sd / 2); rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
        if free(*rect, m=2):
            put(kind, label, rect, 3, tier="slum", front=toward_centre(rect)); break
# organic growth: new shacks only next to existing ones (no lonely huts in the desert)
for k in range(40000):
    if slums >= 330: break
    base = rnd.choice([f for f in feat if f["kind"] == "slum"])
    bx0, bz0, bx1, bz1 = base["rect"]
    t = rnd.choice(SLUM_TYPES); sw, sd = rnd.randint(4, 8), rnd.randint(4, 7)
    side = rnd.randrange(4); gap = rnd.choice((1, 2, 2))
    if side == 0: x0, z0 = bx1 + 1 + gap, rnd.randint(bz0 - 3, bz1)
    elif side == 1: x0, z0 = bx0 - gap - sw, rnd.randint(bz0 - 3, bz1)
    elif side == 2: x0, z0 = rnd.randint(bx0 - 3, bx1), bz1 + 1 + gap
    else: x0, z0 = rnd.randint(bx0 - 3, bx1), bz0 - gap - sd
    rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
    if in_band(rect, R_MID + 6, R_MID + 44) and free(*rect, m=1):
        shack(rect, t, base.get("quarter"))
for k in range(4000):                                   # lean-tos along the cliff foot
    if slums >= 380: break
    a = rnd.uniform(0, 360)
    if abs((a - 90 + 180) % 360 - 180) < 8: continue
    x, z = polar(a, R_MID + 5); x0, z0 = round(x - 2), round(z - 2); rect = (x0, z0, x0 + 4, z0 + 4)
    if free(*rect, m=2):
        shack(rect, "lean-to on the cliff")
# continuous belt: sweep the cliff foot so no stretch of desert is left empty (except the gate approach)
for rr in (R_MID + 9, R_MID + 17, R_MID + 25):
    for a10 in range(0, 3600, 15):
        a = a10 / 10
        if abs((a - 90 + 180) % 360 - 180) < 9: continue
        t = rnd.choice(SLUM_TYPES); sw, sd = rnd.randint(5, 7), rnd.randint(5, 6)
        x, z = polar(a, rr + rnd.uniform(-2, 2)); x0, z0 = round(x - sw / 2), round(z - sd / 2); rect = (x0, z0, x0 + sw - 1, z0 + sd - 1)
        if free(*rect, m=1):
            shack(rect, t, None)
tents = 0
for k in range(3000):
    if tents >= 16: break
    a = rnd.uniform(0, 360); r = rnd.uniform(R_MID + 8, R_MID + 48)
    x, z = polar(a, r); rect = (round(x) - 1, round(z) - 2, round(x) + 1, round(z) + 2)
    if free(*rect, m=2):
        put("tent", "tent + campfire", rect, 3, tier="slum"); tents += 1
wells = 0
for ang in range(15, 360, 45):
    for dr in range(0, 30, 3):
        x, z = polar(ang, R_MID + 30 + dr); rect = (round(x) - 1, round(z) - 1, round(x) + 1, round(z) + 1)
        if free(*rect, m=1): put("well", "slum well", rect, 4); wells += 1; break

np.save("/home/user/mesa-town/v2/roads.npy", occ == 1)
counts = dict(villas=villas, mid=mids, shops=sum(1 for f in feat if f.get("shop")), slums=slums, tents=tents, wells=wells,
              specials=[f["label"] for f in feat if f["kind"] in ("church", "hall", "market", "plaza", "farm")])
print(counts)
json.dump(dict(N=N, C=C, R_UP=R_UP, Y_UP=Y_UP, R_MID=R_MID, Y_MID=Y_MID, R_SLUM=R_SLUM, CASTLE=CASTLE, MOAT=MOAT,
               features=feat, counts=counts), open("/home/user/mesa-town/v2/plan.json", "w"), indent=1)

# ================================================================ drawing
def font(s): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", s)
def fontr(s): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", s)
S = 2
base = np.zeros((N, N, 3), np.uint8)
base[:] = (196, 118, 68)
base[R < R_SLUM] = (222, 150, 92); base[R < R_MID] = (228, 178, 120); base[R < R_UP] = (150, 186, 110)
cliff = ((R >= R_MID - 1) & (R < R_MID + 2)) | ((R >= R_UP - 1) & (R < R_UP + 2))
base[cliff] = (120, 62, 36)
base[occ == 1] = (128, 112, 98)
base[occ == 2] = (92, 54, 34)
moat = (np.maximum(abs(X - C), abs(Z - C)) >= MOAT[0]) & (np.maximum(abs(X - C), abs(Z - C)) <= MOAT[1])
base[moat] = (70, 120, 190)
img = Image.fromarray(base.transpose(1, 0, 2)).resize((N * S, N * S), Image.NEAREST)
PANEL = 760
out = Image.new("RGB", (N * S + PANEL, N * S + 40), (240, 234, 224)); out.paste(img, (0, 40))
d = ImageDraw.Draw(out)
COL = dict(villa=(250, 246, 236), mid=(168, 82, 56), slum=(110, 92, 74), tent=(235, 235, 220), market=(222, 70, 60),
           farm=(140, 168, 60), plaza=(205, 160, 90), castle=(160, 150, 140), gate=(30, 24, 20), tower=(70, 40, 25),
           ramp=(255, 220, 110), well=(70, 140, 220), church=(245, 225, 160), hall=(200, 120, 80))
def R2(rect): x0, z0, x1, z1 = rect; return [x0 * S, z0 * S + 40, (x1 + 1) * S - 1, (z1 + 1) * S + 39]
num = {"villa": 0, "mid": 0}
for f in feat:
    if f["kind"] == "castle": continue
    d.rectangle(R2(f["rect"]), fill=COL[f["kind"]], outline=(30, 20, 15))
    if f["kind"] in num:
        num[f["kind"]] += 1
        if f["kind"] != "slum":
            x0, z0, x1, z1 = f["rect"]
            d.text(((x0 + x1) / 2 * S, (z0 + z1) / 2 * S + 40), str(num[f["kind"]]), font=font(11 if f["kind"] == "villa" else 10),
                   fill=(40, 25, 15) if f["kind"] == "villa" else (255, 255, 255), anchor="mm")
# castle drawn in detail
def cx(v): return (C + v) * S
def cz(v): return (C + v) * S + 40
d.rectangle([cx(-CASTLE), cz(-CASTLE), cx(CASTLE + 1), cz(CASTLE + 1)], fill=(214, 200, 178), outline=(80, 60, 50), width=6)
d.rectangle([cx(-13), cz(-13), cx(14), cz(14)], fill=(150, 140, 130), outline=(40, 30, 25), width=3)
for sx in (-1, 1):
    for sz in (-1, 1):
        d.ellipse([cx(sx * CASTLE - 6), cz(sz * CASTLE - 6), cx(sx * CASTLE + 7), cz(sz * CASTLE + 7)], fill=(130, 120, 110), outline=(40, 30, 25), width=3)
d.text((cx(0.5), cz(0.5)), "KEEP", font=font(16), fill=(255, 255, 255), anchor="mm")
for f in feat:
    if f["kind"] == "gate":
        if "Castle" in f["label"]: continue
        bx = R2(f["rect"]); d.rectangle([bx[2] + 6, bx[1] - 4, bx[2] + 14 + 9 * len(f["label"]), bx[1] + 16], fill=(255, 250, 240))
        d.text((bx[2] + 10, bx[1] - 4), f["label"], font=font(14), fill=(10, 10, 10))
d.text((10, 8), "Canyon Cliff City v2 - site plan (600 x 600 blocks, 1 px = 0.5 block)", font=font(20), fill=(20, 20, 20))
# north arrow + scale
d.polygon([(N * S - 40, 60), (N * S - 52, 92), (N * S - 28, 92)], fill=(20, 20, 20)); d.text((N * S - 40, 100), "N", font=font(16), fill=(20, 20, 20), anchor="mt")
d.line([(20, N * S + 20), (20 + 100 * S, N * S + 20)], fill=(20, 20, 20), width=4); d.text((20, N * S + 0), "100 blocks", font=font(13), fill=(20, 20, 20))

# legend panel
L = N * S + 20; y = 50
def line(t, col=None, f=None, dy=24):
    global y
    if col:
        d.rectangle([L, y + 3, L + 18, y + 19], fill=col, outline=(30, 30, 30))
    d.text((L + (28 if col else 0), y), t, font=f or fontr(15), fill=(20, 20, 20)); y += dy
line("TIERS", f=font(18), dy=28)
line(f"Upper city - plateau at y={Y_UP}, radius {R_UP}", (150, 186, 110))
line(f"Mid city - terrace at y={Y_MID}, radius {R_UP}-{R_MID}", (228, 178, 120))
line(f"Slums - canyon floor y=0, radius {R_MID}-{R_SLUM}", (222, 150, 92))
line(f"Wild mesa (ridges, hoodoos, oasis) to the edge", (196, 118, 68))
line("Cliffs 22 + 20 blocks tall, banded terracotta", (120, 62, 36), dy=34)
line("UPPER CITY (rich)", f=font(18), dy=28)
line("Castle (fortress keep) in a water moat - see right", (214, 200, 178))
line(f"{villas} villas + town mansions, numbered:", (250, 246, 236))
line("   courtyard, terraced, tower, manor, palazzo")
line("Fountain gardens, ring road, inner wall + 7 towers", (205, 160, 90), dy=34)
line("MID CITY (citizens)", f=font(18), dy=28)
line(f"{mids} buildings, numbered: {counts['shops']} shops + {mids - counts['shops']} houses", (168, 82, 56))
line("   26 trades (smithy, bakery, tavern, jeweller, bank,")
line("   tannery, dyer...); 3 districts: adobe W, timber N,")
line("   stone townhouses E; 1-3 floors")
line("Market square: 12 stalls + well", (222, 70, 60))
line("Cathedral, guild hall, bathhouse, inn, barracks", (245, 225, 160))
line("Farms with irrigation", (140, 168, 60))
line("Outer wall on the cliff edge + 11 towers", (92, 54, 34), dy=34)
line("SLUMS (outside the walls)", f=font(18), dy=28)
line(f"{slums} shacks in {len(quarters)} shanty quarters + lean-tos,", (110, 92, 74))
line("   slum chapel, junk market, soup kitchen")
line(f"{tents} tents with campfires, {wells} wells, mud alley ring", (235, 235, 220), dy=34)
line("ROUTE (south side)", f=font(18), dy=28)
line("Main road -> switchback ramp up the cliff ->", (255, 220, 110))
line("   MAIN GATEHOUSE -> mid city -> switchback ->")
line("   UPPER GATE -> avenue -> CASTLE GATEHOUSE")
line("   (drawbridge over the moat)")
out.save("/home/user/mesa-town/v2/site_plan.png")

# ================================================================ castle floor plan (zoom)
Z8 = 9; M = 40
cp = Image.new("RGB", (2 * M * Z8 + 520, 2 * M * Z8 + 140), (240, 234, 224)); g = ImageDraw.Draw(cp)
def P(x, z): return (x + M) * Z8, (z + M) * Z8 + 50
def box(x0, z0, x1, z1, fill, out=(40, 30, 25), w=2, label=None, fs=13):
    a = P(x0, z0); b = P(x1 + 1, z1 + 1); g.rectangle([a, b], fill=fill, outline=out, width=w)
    if label: g.text(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), label, font=font(fs), fill=(20, 20, 20), anchor="mm", align="center")
g.text((10, 10), "Castle - fortress keep (ground floor plan, 1 square = 1 block)", font=font(20), fill=(20, 20, 20))
box(-37, -37, 37, 37, (70, 120, 190), w=0)                          # moat
box(-32, -32, 32, 32, (196, 170, 120), w=0)                         # island
box(-31, -31, 31, 31, (225, 210, 185), (90, 60, 40), 8)             # curtain wall
box(-28, -28, 28, 28, (214, 196, 160), w=0)                         # courtyard
for sx in (-1, 1):
    for sz in (-1, 1):
        a = P(sx * 31 - 6, sz * 31 - 6); b = P(sx * 31 + 7, sz * 31 + 7)
        g.ellipse([a, b], fill=(170, 150, 130), outline=(50, 35, 25), width=3)
        g.text(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), "tower\n+cone", font=font(11), fill=(20, 20, 20), anchor="mm", align="center")
box(-6, 29, 6, 37, (150, 130, 110), label="gatehouse\nportcullis\n+ iron doors", fs=11)
box(-3, 38, 3, 44, (150, 110, 70), label="draw-\nbridge", fs=10)
box(-13, -13, 13, 13, (175, 160, 150), (40, 30, 25), 5)
box(-12, -12, 12, -1, (232, 205, 160), label="GREAT HALL\nlong tables, hearths,\nbanners, chandeliers", fs=12)
box(-12, 1, -2, 12, (220, 190, 150), label="kitchen\n+ pantry", fs=12)
box(2, 1, 12, 12, (210, 200, 190), label="stair hall\n+ guards", fs=12)
box(-1, 1, 1, 12, (200, 180, 160))
box(-26, -26, -17, -8, (190, 160, 120), label="chapel", fs=12)
box(-26, 6, -17, 26, (180, 150, 110), label="barracks\n+ armoury", fs=12)
box(17, -26, 26, -8, (180, 150, 110), label="stables", fs=12)
box(17, 6, 26, 18, (170, 140, 110), label="smithy", fs=12)
box(19, 21, 23, 25, (90, 150, 220), label="well", fs=10)
box(-8, 18, 8, 26, (150, 186, 110), label="garden + fountain", fs=11)
box(17, -5, 26, 3, (200, 180, 140), label="granary", fs=11)
# right-side notes
L = 2 * M * Z8 + 20; y = 60
for t, f in [("KEEP - 27 x 27, 4 floors + roof", font(16)),
             ("Basement: dungeon (cells with iron bars, iron-door", fontr(14)), ("   gaol with lever), wine cellar, treasury vault", fontr(14)),
             ("Floor 1: great hall, kitchen, stair hall", fontr(14)), ("Floor 2: THRONE ROOM (double height, carpet,", fontr(14)),
             ("   throne dais, pillars, banners) + war room", fontr(14)), ("Floor 3: lord's chambers, guest rooms, library", fontr(14)),
             ("Roof: battlements, 4 corner turrets with steep", fontr(14)), ("   cone roofs, central spire with bell", fontr(14)),
             ("", fontr(10)),
             ("CURTAIN WALL - 62 x 62, 12 high", font(16)), ("   walkway + crenellations all round", fontr(14)),
             ("   4 round corner towers (r=6, 22 high), cones", fontr(14)), ("   gatehouse: iron doors with buttons both", fontr(14)),
             ("   sides (they actually open), portcullis bars", fontr(14)), ("", fontr(10)),
             ("COURTYARD", font(16)), ("   chapel, barracks + armoury, stables,", fontr(14)),
             ("   smithy, granary, well, garden + fountain", fontr(14)), ("", fontr(10)),
             ("MOAT - water, 4 wide, 3 deep, fully contained", font(16)),
             ("   drawbridge (spruce) from the upper avenue", fontr(14)), ("", fontr(10)),
             ("Roofs: gradient tiles, ridge caps, finials,", fontr(14)), ("   cones + spires (no flat stair roofs)", fontr(14))]:
    g.text((L, y), t, font=f, fill=(20, 20, 20)); y += 24
cp.save("/home/user/mesa-town/v2/castle_plan.png")
print("ok")
