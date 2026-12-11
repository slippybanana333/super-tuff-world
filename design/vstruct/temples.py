"""Desert pyramid, jungle temple and swamp hut: ported from DesertPyramidPiece, JungleTemplePiece, SwampHutPiece."""
import os, sys
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from jrand import JRandom
from core import Piece, make_box, rand_dir, N, E, S, W, HORIZ, DVEC, D2D, BB
import jigsaw as J

ORANGE, BLUE = "orange_terracotta", "blue_terracotta"
def stairs(block, f):
    return f"{block}[facing={f},half=bottom,shape=straight,waterlogged=false]"
def wire(**sides):
    p = {k: sides.get(k, "none") for k in ("north", "east", "south", "west")}
    return "redstone_wire[" + ",".join(f"{k}={v}" for k, v in p.items()) + ",power=0]"

class Scattered(Piece):
    def __init__(self, r, west, north, w, h, d):
        o = rand_dir(r)
        super().__init__(0, make_box(west, 64, north, o, w, h, d), o)
        self.w, self.h, self.d = w, h, d
        self.hpos = -1
    def avg_ground(self, cv, off):
        tot = n = 0
        for z in range(self.bb.z0, self.bb.z1 + 1):
            for x in range(self.bb.x0, self.bb.x1 + 1):
                tot += cv.first_free(x, z); n += 1
        self.hpos = tot // n
        self.bb.move(0, self.hpos - self.bb.y0 + off, 0)
    def lowest_ground(self, cv, off):
        lo = min(cv.first_free(x, z) for z in range(self.bb.z0, self.bb.z1 + 1) for x in range(self.bb.x0, self.bb.x1 + 1))
        self.hpos = lo
        self.bb.move(0, lo - self.bb.y0 + off, 0)
    def extra_nbt(self):
        return {"Width": tag.Int(self.w), "Height": tag.Int(self.h), "Depth": tag.Int(self.d), "HPos": tag.Int(self.hpos)}

def lowest_corner(cv, x0, z0, w, d):
    return min(cv.top(x, z, "wg") + 1 for x, z in ((x0, z0), (x0 + w, z0), (x0, z0 + d), (x0 + w, z0 + d)))

# ------------------------------------------------------------------ desert pyramid
class DesertPyramid(Scattered):
    TYPE = "TeDP"
    def __init__(self, r, west, north):
        super().__init__(r, west, north, 21, 15, 21)
        self.sand = []; self.roof = None
    def extra_nbt(self):
        e = super().extra_nbt()
        for i in range(4):
            e[f"hasPlacedChest{i}"] = tag.Byte(1)
        return e
    def post(self, cv, r):
        P = lambda st, x, y, z: self.place(cv, st, x, y, z)
        B = lambda x0, y0, z0, x1, y1, z1, e, f, sk=False: self.box(cv, x0, y0, z0, x1, y1, z1, e, f, sk)
        w, d = self.w, self.d
        self.lowest_ground(cv, -r.next_int(3))
        B(0, -4, 0, w - 1, 0, d - 1, "sandstone", "sandstone")
        for p in range(1, 10):
            B(p, p, p, w - 1 - p, p, d - 1 - p, "sandstone", "sandstone")
            B(p + 1, p, p + 1, w - 2 - p, p, d - 2 - p, "air", "air")
        for x in range(w):
            for z in range(d):
                self.fill_column_down(cv, "sandstone", x, -5, z)
        ns, ss, es, ws = (stairs("sandstone_stairs", f) for f in (N, S, E, W))
        B(0, 0, 0, 4, 9, 4, "sandstone", "air"); B(1, 10, 1, 3, 10, 3, "sandstone", "sandstone")
        P(ns, 2, 10, 0); P(ss, 2, 10, 4); P(es, 0, 10, 2); P(ws, 4, 10, 2)
        B(w - 5, 0, 0, w - 1, 9, 4, "sandstone", "air"); B(w - 4, 10, 1, w - 2, 10, 3, "sandstone", "sandstone")
        P(ns, w - 3, 10, 0); P(ss, w - 3, 10, 4); P(es, w - 5, 10, 2); P(ws, w - 1, 10, 2)
        B(8, 0, 0, 12, 4, 4, "sandstone", "air"); B(9, 1, 0, 11, 3, 4, "air", "air")
        for (x, y) in ((9, 1), (9, 2), (9, 3), (10, 3), (11, 3), (11, 2), (11, 1)):
            P("cut_sandstone", x, y, 1)
        B(4, 1, 1, 8, 3, 3, "sandstone", "air"); B(4, 1, 2, 8, 2, 2, "air", "air")
        B(12, 1, 1, 16, 3, 3, "sandstone", "air"); B(12, 1, 2, 16, 2, 2, "air", "air")
        B(5, 4, 5, w - 6, 4, d - 6, "sandstone", "sandstone"); B(9, 4, 9, 11, 4, 11, "air", "air")
        for (x, z) in ((8, 8), (12, 8), (8, 12), (12, 12)):
            B(x, 1, z, x, 3, z, "cut_sandstone", "cut_sandstone")
        B(1, 1, 5, 4, 4, 11, "sandstone", "sandstone"); B(w - 5, 1, 5, w - 2, 4, 11, "sandstone", "sandstone")
        B(6, 7, 9, 6, 7, 11, "sandstone", "sandstone"); B(w - 7, 7, 9, w - 7, 7, 11, "sandstone", "sandstone")
        B(5, 5, 9, 5, 7, 11, "cut_sandstone", "cut_sandstone"); B(w - 6, 5, 9, w - 6, 7, 11, "cut_sandstone", "cut_sandstone")
        for (x, y) in ((5, 5), (5, 6), (6, 6), (w - 6, 5), (w - 6, 6), (w - 7, 6)):
            P("air", x, y, 10)
        B(2, 4, 4, 2, 6, 4, "air", "air"); B(w - 3, 4, 4, w - 3, 6, 4, "air", "air")
        P(ns, 2, 4, 5); P(ns, 2, 3, 4); P(ns, w - 3, 4, 5); P(ns, w - 3, 3, 4)
        B(1, 1, 3, 2, 2, 3, "sandstone", "sandstone"); B(w - 3, 1, 3, w - 2, 2, 3, "sandstone", "sandstone")
        P("sandstone", 1, 1, 2); P("sandstone", w - 2, 1, 2)
        P("sandstone_slab[type=bottom,waterlogged=false]", 1, 2, 2); P("sandstone_slab[type=bottom,waterlogged=false]", w - 2, 2, 2)
        P(ws, 2, 1, 2); P(es, w - 3, 1, 2)
        B(4, 3, 5, 4, 3, 17, "sandstone", "sandstone"); B(w - 5, 3, 5, w - 5, 3, 17, "sandstone", "sandstone")
        B(3, 1, 5, 4, 2, 16, "air", "air"); B(w - 6, 1, 5, w - 5, 2, 16, "air", "air")
        for z in range(5, 18, 2):
            P("cut_sandstone", 4, 1, z); P("chiseled_sandstone", 4, 2, z); P("cut_sandstone", w - 5, 1, z); P("chiseled_sandstone", w - 5, 2, z)
        for (x, z) in ((10, 7), (10, 8), (9, 9), (11, 9), (8, 10), (12, 10), (7, 10), (13, 10), (9, 11), (11, 11), (10, 12), (10, 13)):
            P(ORANGE, x, 0, z)
        P(BLUE, 10, 0, 10)
        for x in (0, w - 1):
            for (y, a, b, c) in ((2, "cut_sandstone", ORANGE, "cut_sandstone"), (3, "cut_sandstone", ORANGE, "cut_sandstone"), (4, ORANGE, "chiseled_sandstone", ORANGE),
                                 (5, "cut_sandstone", ORANGE, "cut_sandstone"), (6, ORANGE, "chiseled_sandstone", ORANGE), (7, ORANGE, ORANGE, ORANGE),
                                 (8, "cut_sandstone", "cut_sandstone", "cut_sandstone")):
                P(a, x, y, 1); P(b, x, y, 2); P(c, x, y, 3)
        for x in (2, w - 3):
            for (y, a, b, c) in ((2, "cut_sandstone", ORANGE, "cut_sandstone"), (3, "cut_sandstone", ORANGE, "cut_sandstone"), (4, ORANGE, "chiseled_sandstone", ORANGE),
                                 (5, "cut_sandstone", ORANGE, "cut_sandstone"), (6, ORANGE, "chiseled_sandstone", ORANGE), (7, ORANGE, ORANGE, ORANGE),
                                 (8, "cut_sandstone", "cut_sandstone", "cut_sandstone")):
                P(a, x - 1, y, 0); P(b, x, y, 0); P(c, x + 1, y, 0)
        B(8, 4, 0, 12, 6, 0, "cut_sandstone", "cut_sandstone")
        P("air", 8, 6, 0); P("air", 12, 6, 0)
        P(ORANGE, 9, 5, 0); P("chiseled_sandstone", 10, 5, 0); P(ORANGE, 11, 5, 0)
        B(8, -14, 8, 12, -11, 12, "cut_sandstone", "cut_sandstone")
        B(8, -10, 8, 12, -10, 12, "chiseled_sandstone", "chiseled_sandstone")
        B(8, -9, 8, 12, -9, 12, "cut_sandstone", "cut_sandstone")
        B(8, -8, 8, 12, -1, 12, "sandstone", "sandstone")
        B(9, -11, 9, 11, -1, 11, "air", "air")
        P("stone_pressure_plate[powered=false]", 10, -11, 10)
        B(9, -13, 9, 11, -13, 11, "tnt[unstable=false]", "air")
        for (x, z, cx, cz) in ((8, 10, 7, 10), (12, 10, 13, 10), (10, 8, 10, 7), (10, 12, 10, 13)):
            P("air", x, -11, z); P("air", x, -10, z); P("chiseled_sandstone", cx, -10, cz); P("cut_sandstone", cx, -11, cz)
        for dname in HORIZ:
            dx, dz = DVEC[dname]
            self.chest(cv, r, 10 + dx * 2, -11, 10 + dz * 2, "chests/desert_pyramid")
        self.cellar(cv, r)
    def put_sand(self, x, y, z):
        self.sand.append(self.wpos(x, y, z))
    def cellar(self, cv, r):
        x, y, z = 16, -4, 13
        P = lambda st, a, b, c: self.place(cv, st, a, b, c)
        wst = stairs("sandstone_stairs", W)
        P(wst, 13, -1, 17); P(wst, 14, -2, 17); P(wst, 15, -3, 17)
        v = r.next_bool()
        for dx in (-4, -3, -2, -1, 0):
            P("sand", x + dx, y + 4, z + 4)
        P("sand", x - 2, y + 3, z + 4); P("sand" if v else "sandstone", x - 1, y + 3, z + 4); P("sand" if not v else "sandstone", x, y + 3, z + 4)
        P("sand", x - 1, y + 2, z + 4); P("sandstone", x, y + 2, z + 4); P("sand", x, y + 1, z + 4)
        B = lambda x0, y0, z0, x1, y1, z1, st: self.box(cv, x0, y0, z0, x1, y1, z1, st, st, True)
        for (yy, st) in ((y + 1, "cut_sandstone"), (y + 2, "chiseled_sandstone"), (-1, "cut_sandstone")):
            B(x - 3, yy, z - 3, x - 3, yy, z + 2, st); B(x + 3, yy, z - 3, x + 3, yy, z + 2, st)
            B(x - 3, yy, z - 3, x + 3, yy, z - 2, st); B(x - 3, yy, z + 3, x + 3, yy, z + 3, st)
        for a in range(y + 1, y + 4):
            for b in range(x - 2, x + 3):
                for c in range(z - 2, z + 3):
                    self.put_sand(b, a, c)
        for b in range(x - 2, x + 3):
            for c in range(z - 2, z + 3):
                P("sandstone" if r.next_float() < 0.33 else "sand", b, y + 4, c)
        rx, rz = r.next_int_between(x - 2, x + 2), r.next_int_between(z - 2, z + 2)
        self.roof = self.wpos(rx, y + 4, rz)
        P(BLUE, x, y, z)
        for (a, c) in ((1, -1), (1, 1), (-1, -1), (-1, 1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            P(ORANGE, x + a, y, z + c)
        P(ORANGE, x + 3, y, z); self.put_sand(x + 3, y + 1, z); self.put_sand(x + 3, y + 2, z)
        P("cut_sandstone", x + 4, y + 1, z); P("chiseled_sandstone", x + 4, y + 2, z)
        P(ORANGE, x - 3, y, z); self.put_sand(x - 3, y + 1, z); self.put_sand(x - 3, y + 2, z)
        P("cut_sandstone", x - 4, y + 1, z); P("chiseled_sandstone", x - 4, y + 2, z)
        P(ORANGE, x, y, z + 3); self.put_sand(x, y + 1, z + 3); self.put_sand(x, y + 2, z + 3)
        P(ORANGE, x, y, z - 3); self.put_sand(x, y + 1, z - 3); self.put_sand(x, y + 2, z - 3)
        P("cut_sandstone", x, y + 1, z - 4); P("chiseled_sandstone", x, -2, z - 4)
    def after(self, cv, r):
        def sus(p):
            cv.set(*p, "suspicious_sand[dusted=0]")
            cv.set_be(*p, "brushable_block", {"LootTable": tag.String("minecraft:archaeology/desert_pyramid"), "LootTableSeed": tag.Long(r.next_long())})
        sus(self.roof)
        uniq = sorted(set(self.sand))
        for i in range(len(uniq) - 1, 0, -1):
            j = r.next_int(i + 1); uniq[i], uniq[j] = uniq[j], uniq[i]
        n = min(len(uniq), r.next_int_between(5, 7))
        for p in uniq:
            if n > 0:
                n -= 1; sus(p)
            else:
                cv.set(*p, "sand")

# ------------------------------------------------------------------ jungle temple
class JungleTemple(Scattered):
    TYPE = "TeJP"
    def __init__(self, r, west, north):
        super().__init__(r, west, north, 12, 10, 15)
    def extra_nbt(self):
        e = super().extra_nbt()
        for k in ("placedMainChest", "placedHiddenChest", "placedTrap1", "placedTrap2"):
            e[k] = tag.Byte(1)
        return e
    def post(self, cv, r):
        self.avg_ground(cv, 0)
        sel = lambda rr, x, y, z, e: "cobblestone" if rr.next_float() < 0.4 else "mossy_cobblestone"
        G = lambda x0, y0, z0, x1, y1, z1: self.box_sel(cv, x0, y0, z0, x1, y1, z1, False, r, sel)
        A = lambda *a: self.air_box(cv, *a)
        P = lambda st, x, y, z: self.place(cv, st, x, y, z)
        w, d = self.w, self.d
        G(0, -4, 0, w - 1, 0, d - 1)
        for b in ((2, 1, 2, 9, 2, 2), (2, 1, 12, 9, 2, 12), (2, 1, 3, 2, 2, 11), (9, 1, 3, 9, 2, 11), (1, 3, 1, 10, 6, 1), (1, 3, 13, 10, 6, 13),
                  (1, 3, 2, 1, 6, 12), (10, 3, 2, 10, 6, 12), (2, 3, 2, 9, 3, 12), (2, 6, 2, 9, 6, 12), (3, 7, 3, 8, 7, 11), (4, 8, 4, 7, 8, 10)):
            G(*b)
        for b in ((3, 1, 3, 8, 2, 11), (4, 3, 6, 7, 3, 9), (2, 4, 2, 9, 5, 12), (4, 6, 5, 7, 6, 9), (5, 7, 6, 6, 7, 8), (5, 1, 2, 6, 2, 2),
                  (5, 2, 12, 6, 2, 12), (5, 5, 1, 6, 5, 1), (5, 5, 13, 6, 5, 13)):
            A(*b)
        for (x, z) in ((1, 5), (10, 5), (1, 9), (10, 9)):
            P("air", x, 5, z)
        for z2 in (0, 14):
            for x in (2, 4, 7, 9):
                G(x, 4, z2, x, 5, z2)
        G(5, 6, 0, 6, 6, 0)
        for x in (0, 11):
            for z3 in range(2, 13, 2):
                G(x, 4, z3, x, 5, z3)
            G(x, 6, 5, x, 6, 5); G(x, 6, 9, x, 6, 9)
        for (x, z) in ((2, 2), (9, 2), (2, 12), (9, 12)):
            G(x, 7, z, x, 9, z)
        for (x, z) in ((4, 4), (7, 4), (4, 10), (7, 10)):
            G(x, 9, z, x, 9, z)
        G(5, 9, 7, 6, 9, 7)
        es, ws, ss, ns = (stairs("cobblestone_stairs", f) for f in (E, W, S, N))
        P(ns, 5, 9, 6); P(ns, 6, 9, 6); P(ss, 5, 9, 8); P(ss, 6, 9, 8)
        for x in (4, 5, 6, 7):
            P(ns, x, 0, 0)
        for x in (4, 7):
            P(ns, x, 1, 8); P(ns, x, 2, 9); P(ns, x, 3, 10)
        G(4, 1, 9, 4, 1, 9); G(7, 1, 9, 7, 1, 9); G(4, 1, 10, 7, 2, 10); G(5, 4, 5, 6, 4, 5)
        P(es, 4, 4, 5); P(ws, 7, 4, 5)
        for i in range(4):
            P(ss, 5, -i, 6 + i); P(ss, 6, -i, 6 + i)
            A(5, -i, 7 + i, 6, -i, 9 + i)
        A(1, -3, 12, 10, -1, 13); A(1, -3, 1, 3, -1, 13); A(1, -3, 1, 9, -1, 5)
        for z in range(1, 14, 2):
            G(1, -3, z, 1, -2, z)
        for z in range(2, 13, 2):
            G(1, -1, z, 3, -1, z)
        G(2, -2, 1, 5, -2, 1); G(7, -2, 1, 9, -2, 1); G(6, -3, 1, 6, -3, 1); G(6, -1, 1, 6, -1, 1)
        hook = lambda f: f"tripwire_hook[attached=true,facing={f},powered=false]"
        tw = lambda **k: "tripwire[attached=true,disarmed=false,powered=false," + ",".join(f"{s}={'true' if s in k else 'false'}" for s in ("east", "north", "south", "west")) + "]"
        P(hook(E), 1, -3, 8); P(hook(W), 4, -3, 8); P(tw(east=1, west=1), 2, -3, 8); P(tw(east=1, west=1), 3, -3, 8)
        wns = wire(north="side", south="side")
        for z in range(2, 8):
            P(wns, 5, -3, z)
        P(wire(north="side", west="side"), 5, -3, 1); P(wire(east="side", west="side"), 4, -3, 1)
        P("mossy_cobblestone", 3, -3, 1)
        self.dispenser(cv, r, 3, -2, 1, N, "chests/jungle_temple_dispenser")
        P("vine[east=false,north=false,south=true,up=false,west=false]", 3, -2, 2)
        P(hook(N), 7, -3, 1); P(hook(S), 7, -3, 5)
        for z in (2, 3, 4):
            P(tw(north=1, south=1), 7, -3, z)
        P(wire(east="side", west="side"), 8, -3, 6); P(wire(west="side", south="side"), 9, -3, 6)
        P(wire(north="side", south="up"), 9, -3, 5)
        P("mossy_cobblestone", 9, -3, 4); P(wns, 9, -2, 4)
        self.dispenser(cv, r, 9, -2, 3, W, "chests/jungle_temple_dispenser")
        P("vine[east=true,north=false,south=false,up=false,west=false]", 8, -1, 3); P("vine[east=true,north=false,south=false,up=false,west=false]", 8, -2, 3)
        self.chest(cv, r, 8, -3, 3, "chests/jungle_temple")
        for (x, y, z) in ((9, -3, 2), (8, -3, 1), (4, -3, 5), (5, -2, 5), (5, -1, 5), (6, -3, 5), (7, -2, 5), (7, -1, 5), (8, -3, 5)):
            P("mossy_cobblestone", x, y, z)
        G(9, -1, 1, 9, -1, 5)
        A(8, -3, 8, 10, -1, 10)
        for x in (8, 9, 10):
            P("chiseled_stone_bricks", x, -2, 11)
            P("lever[face=wall,facing=north,powered=false]", x, -2, 12)
        G(8, -3, 8, 8, -3, 10); G(10, -3, 8, 10, -3, 10)
        P("mossy_cobblestone", 10, -2, 9)
        P(wns, 8, -2, 9); P(wns, 8, -2, 10)
        P(wire(north="side", south="side", east="side", west="side"), 10, -1, 9)
        P("sticky_piston[extended=false,facing=up]", 9, -2, 8)
        P("sticky_piston[extended=false,facing=west]", 10, -2, 8); P("sticky_piston[extended=false,facing=west]", 10, -1, 8)
        P("repeater[delay=1,facing=north,locked=false,powered=false]", 10, -2, 10)
        self.chest(cv, r, 9, -3, 10, "chests/jungle_temple")

# ------------------------------------------------------------------ swamp hut
class SwampHut(Scattered):
    TYPE = "TeSH"
    def __init__(self, r, west, north):
        super().__init__(r, west, north, 7, 7, 9)
    def extra_nbt(self):
        e = super().extra_nbt(); e["Witch"] = tag.Byte(1); e["Cat"] = tag.Byte(1); return e
    def post(self, cv, r):
        self.avg_ground(cv, 0)
        B = lambda x0, y0, z0, x1, y1, z1, st: self.box(cv, x0, y0, z0, x1, y1, z1, st, st)
        P = lambda st, x, y, z: self.place(cv, st, x, y, z)
        sp = "spruce_planks"
        for b in ((1, 1, 1, 5, 1, 7), (1, 4, 2, 5, 4, 7), (2, 1, 0, 4, 1, 0), (2, 2, 2, 3, 3, 2), (1, 2, 3, 1, 3, 6), (5, 2, 3, 5, 3, 6), (2, 2, 7, 4, 3, 7)):
            B(*b, sp)
        for (x, z) in ((1, 2), (5, 2), (1, 7), (5, 7)):
            B(x, 0, z, x, 3, z, "oak_log[axis=y]")
        P("oak_fence", 2, 3, 2); P("oak_fence", 3, 3, 7)
        P("air", 1, 3, 4); P("air", 5, 3, 4); P("air", 5, 3, 5)
        P("potted_red_mushroom", 1, 3, 5); P("crafting_table", 3, 2, 6); P("cauldron", 4, 2, 6)
        P("oak_fence", 1, 2, 1); P("oak_fence", 5, 2, 1)
        ns, es, ws, ss = (stairs("spruce_stairs", f) for f in (N, E, W, S))
        B(0, 4, 1, 6, 4, 1, ns); B(0, 4, 2, 0, 4, 7, es); B(6, 4, 2, 6, 4, 7, ws); B(0, 4, 8, 6, 4, 8, ss)
        P(ns.replace("straight", "outer_right"), 0, 4, 1); P(ns.replace("straight", "outer_left"), 6, 4, 1)
        P(ss.replace("straight", "outer_left"), 0, 4, 8); P(ss.replace("straight", "outer_right"), 6, 4, 8)
        for z in (2, 7):
            for x in (1, 5):
                self.fill_column_down(cv, "oak_log[axis=y]", x, -1, z)
        px, py, pz = self.wpos(2, 2, 5)
        for mob in ("witch", "cat"):
            n = tag.Compound({"id": tag.String("minecraft:" + mob), "Pos": tag.List[tag.Double]([tag.Double(px + .5), tag.Double(py), tag.Double(pz + .5)]),
                              "Rotation": tag.List[tag.Float]([tag.Float(0), tag.Float(0)]), "PersistenceRequired": tag.Byte(1)})
            if mob == "cat":
                n["variant"] = tag.String("minecraft:all_black")
            cv.W.add_entity(n, px + .5, pz + .5)

# ------------------------------------------------------------------ entry points
def build(cv, seed, cx, cz, kind):
    r = JRandom(); r.set_large_feature_seed(seed, cx, cz)
    x0, z0 = cx * 16, cz * 16
    if kind in ("desert_pyramid", "jungle_pyramid"):
        w, d = (21, 21) if kind == "desert_pyramid" else (12, 15)
        if lowest_corner(cv, x0, z0, w, d) < 63:          # SinglePieceStructure: not below sea level
            return None
    cls = {"desert_pyramid": DesertPyramid, "jungle_pyramid": JungleTemple, "swamp_hut": SwampHut}[kind]
    p = cls(r, x0, z0)
    dr = JRandom(); dr.set_decoration_seed(seed, cx, cz)
    J.clear_trees(cv, [BB(p.bb.x0, cv.first_free(x0, z0) - 6, p.bb.z0, p.bb.x1, cv.first_free(x0, z0) + 16, p.bb.z1)])
    p.post(cv, dr)
    if kind == "desert_pyramid":
        p.after(cv, dr)
    cv.add_start("minecraft:" + kind, cx, cz, [p.nbt()], p.bb)
    return p.bb
