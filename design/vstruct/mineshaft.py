"""Mineshafts (normal + mesa), ported from MineshaftStructure / MineshaftPieces."""
import os, sys
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Piece, Builder, BB, N, E, S, W, D2D, is_air, is_liquid, solid_render, spawner_nbt
from jrand import JRandom

TYPES = {"normal": ("oak_log[axis=y]", "oak_planks", "oak_fence"), "mesa": ("dark_oak_log[axis=y]", "dark_oak_planks", "dark_oak_fence")}
CA = "cave_air"
def fence(f, **k):
    p = {s: "true" if s in k else "false" for s in ("east", "north", "south", "west")}
    return f"{f}[" + ",".join(f"{s}={v}" for s, v in p.items()) + ",waterlogged=false]"

def replaceable(s):
    n = s.split("[")[0]
    return is_air(s) or n in ("water", "lava", "glow_lichen", "seagrass", "tall_seagrass") or "waterlogged=true" in s and False
def sturdy_up(s):
    n = s.split("[")[0]
    if is_air(s) or n in ("water", "lava"):
        return False
    if n.endswith("_slab"):
        return "type=top" in s or "type=double" in s
    if n.endswith("_stairs"):
        return "half=top" in s
    return solid_render(s) or n.endswith(("_leaves",)) or n in ("glass", "ice", "chest") and False or solid_render(s)
def falling(s):
    return s.split("[")[0] in ("sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel", "anvil", "pointed_dripstone") or "concrete_powder" in s

class MSPiece(Piece):
    def __init__(self, depth, box, typ, orientation=None):
        super().__init__(depth, box, orientation)
        self.mtype = typ
        self.wood, self.planks, self.fence = TYPES[typ]
    def can_replace(self, lv, x, y, z):
        n = self.get(lv, x, y, z).split("[")[0]
        return n not in (self.planks, self.wood.split("[")[0], self.fence, "iron_chain")
    def extra_nbt(self):
        return {"MST": tag.Int(0 if self.mtype == "normal" else 1)}
    def invalid(self, lv):
        b = self.bb
        x0, y0, z0, x1, y1, z1 = b.x0 - 1, b.y0 - 1, b.z0 - 1, b.x1 + 1, b.y1 + 1, b.z1 + 1
        liq = lambda x, y, z: lv.get(x, y, z).split("[")[0] in ("water", "lava") or "waterlogged=true" in lv.get(x, y, z)
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if liq(x, y0, z) or liq(x, y1, z): return True
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                if liq(x, y, z0) or liq(x, y, z1): return True
        for z in range(z0, z1 + 1):
            for y in range(y0, y1 + 1):
                if liq(x0, y, z) or liq(x1, y, z): return True
        return False
    def set_planks(self, lv, x, y, z):
        if not self.is_interior(lv, x, y, z):
            return
        p = self.wpos(x, y, z)
        if not sturdy_up(lv.get(*p)):
            lv.set(*p, self.planks)
    def supporting(self, lv, x0, x1, y1, z0):
        return all(not is_air(self.get(lv, x, y1 + 1, z0)) for x in range(x0, x1 + 1))

def gen_add(start, b, r, x, y, z, d, depth):
    if depth > 8:
        return None
    if abs(x - start.bb.x0) > 80 or abs(z - start.bb.z0) > 80:
        return None
    p = random_piece(b, r, x, y, z, d, depth + 1, start.mtype)
    if p is not None:
        b.add(p); p.add_children(start, b, r)
    return p

def random_piece(b, r, x, y, z, d, depth, typ):
    sel = r.next_int(100)
    if sel >= 80:
        box = Crossing.find(b, r, x, y, z, d)
        if box is not None:
            return Crossing(depth, box, d, typ)
    elif sel >= 70:
        box = Stairs.find(b, r, x, y, z, d)
        if box is not None:
            return Stairs(depth, box, d, typ)
    else:
        box = Corridor.find(b, r, x, y, z, d)
        if box is not None:
            return Corridor(depth, r, box, d, typ)
    return None

class Crossing(MSPiece):
    TYPE = "MSCrossing"
    def __init__(self, depth, box, d, typ):
        super().__init__(depth, box, typ)
        self.dir = d; self.two = box.ys() > 3
    def extra_nbt(self):
        e = super().extra_nbt(); e["tf"] = tag.Byte(int(self.two)); e["D"] = tag.Int(D2D[self.dir]); return e
    @staticmethod
    def find(b, r, x, y, z, d):
        y1 = 6 if r.next_int(4) == 0 else 2
        bx = {S: (-1, 0, 0, 3, y1, 4), W: (-4, 0, -1, 0, y1, 3), E: (0, 0, -1, 4, y1, 3)}.get(d, (-1, 0, -4, 3, y1, 0))
        box = BB(bx[0] + x, bx[1] + y, bx[2] + z, bx[3] + x, bx[4] + y, bx[5] + z)
        return None if b.collision(box) else box
    def add_children(self, st, b, r):
        g = self.gen_depth; bb = self.bb
        nN = lambda: gen_add(st, b, r, bb.x0 + 1, bb.y0, bb.z0 - 1, N, g)
        nS = lambda: gen_add(st, b, r, bb.x0 + 1, bb.y0, bb.z1 + 1, S, g)
        nW = lambda: gen_add(st, b, r, bb.x0 - 1, bb.y0, bb.z0 + 1, W, g)
        nE = lambda: gen_add(st, b, r, bb.x1 + 1, bb.y0, bb.z0 + 1, E, g)
        order = {S: (nS, nW, nE), W: (nN, nS, nW), E: (nN, nS, nE)}.get(self.dir, (nN, nW, nE))
        for f in order:
            f()
        if self.two:
            y = bb.y0 + 4
            if r.next_bool(): gen_add(st, b, r, bb.x0 + 1, y, bb.z0 - 1, N, g)
            if r.next_bool(): gen_add(st, b, r, bb.x0 - 1, y, bb.z0 + 1, W, g)
            if r.next_bool(): gen_add(st, b, r, bb.x1 + 1, y, bb.z0 + 1, E, g)
            if r.next_bool(): gen_add(st, b, r, bb.x0 + 1, y, bb.z1 + 1, S, g)
    def post(self, lv, r):
        if self.invalid(lv):
            return
        bb = self.bb
        Bx = lambda *a: self.box(lv, *a, CA, CA)
        if self.two:
            Bx(bb.x0 + 1, bb.y0, bb.z0, bb.x1 - 1, bb.y0 + 2, bb.z1)
            Bx(bb.x0, bb.y0, bb.z0 + 1, bb.x1, bb.y0 + 2, bb.z1 - 1)
            Bx(bb.x0 + 1, bb.y1 - 2, bb.z0, bb.x1 - 1, bb.y1, bb.z1)
            Bx(bb.x0, bb.y1 - 2, bb.z0 + 1, bb.x1, bb.y1, bb.z1 - 1)
            Bx(bb.x0 + 1, bb.y0 + 3, bb.z0 + 1, bb.x1 - 1, bb.y0 + 3, bb.z1 - 1)
        else:
            Bx(bb.x0 + 1, bb.y0, bb.z0, bb.x1 - 1, bb.y1, bb.z1)
            Bx(bb.x0, bb.y0, bb.z0 + 1, bb.x1, bb.y1, bb.z1 - 1)
        for (x, z) in ((bb.x0 + 1, bb.z0 + 1), (bb.x0 + 1, bb.z1 - 1), (bb.x1 - 1, bb.z0 + 1), (bb.x1 - 1, bb.z1 - 1)):
            if not is_air(self.get(lv, x, bb.y1 + 1, z)):
                self.box(lv, x, bb.y0, z, x, bb.y1, z, self.planks, CA)
        for x in range(bb.x0, bb.x1 + 1):
            for z in range(bb.z0, bb.z1 + 1):
                self.set_planks(lv, x, bb.y0 - 1, z)

class Stairs(MSPiece):
    TYPE = "MSStairs"
    def __init__(self, depth, box, d, typ):
        super().__init__(depth, box, typ, d)
    @staticmethod
    def find(b, r, x, y, z, d):
        bx = {S: (0, -5, 0, 2, 2, 8), W: (-8, -5, 0, 0, 2, 2), E: (0, -5, 0, 8, 2, 2)}.get(d, (0, -5, -8, 2, 2, 0))
        box = BB(bx[0] + x, bx[1] + y, bx[2] + z, bx[3] + x, bx[4] + y, bx[5] + z)
        return None if b.collision(box) else box
    def add_children(self, st, b, r):
        g = self.gen_depth; bb = self.bb; o = self.orientation
        if o == S: gen_add(st, b, r, bb.x0, bb.y0, bb.z1 + 1, S, g)
        elif o == W: gen_add(st, b, r, bb.x0 - 1, bb.y0, bb.z0, W, g)
        elif o == E: gen_add(st, b, r, bb.x1 + 1, bb.y0, bb.z0, E, g)
        else: gen_add(st, b, r, bb.x0, bb.y0, bb.z0 - 1, N, g)
    def post(self, lv, r):
        if self.invalid(lv):
            return
        self.box(lv, 0, 5, 0, 2, 7, 1, CA, CA)
        self.box(lv, 0, 0, 7, 2, 2, 8, CA, CA)
        for i in range(5):
            self.box(lv, 0, 5 - i - (1 if i < 4 else 0), 2 + i, 2, 7 - i, 2 + i, CA, CA)

class Corridor(MSPiece):
    TYPE = "MSCorridor"
    def __init__(self, depth, r, box, d, typ):
        super().__init__(depth, box, typ, d)
        self.rails = r.next_int(3) == 0
        self.spider = not self.rails and r.next_int(23) == 0
        self.num = (box.zs() if d in (N, S) else box.xs()) // 5
    def extra_nbt(self):
        e = super().extra_nbt()
        e.update({"hr": tag.Byte(int(self.rails)), "sc": tag.Byte(int(self.spider)), "hps": tag.Byte(int(self.spider)), "Num": tag.Int(self.num)})
        return e
    @staticmethod
    def find(b, r, x, y, z, d):
        n = r.next_int(3) + 2
        while n > 0:
            L = n * 5
            bx = {S: (0, 0, 0, 2, 2, L - 1), W: (-(L - 1), 0, 0, 0, 2, 2), E: (0, 0, 0, L - 1, 2, 2)}.get(d, (0, 0, -(L - 1), 2, 2, 0))
            box = BB(bx[0] + x, bx[1] + y, bx[2] + z, bx[3] + x, bx[4] + y, bx[5] + z)
            if b.collision(box) is None:
                return box
            n -= 1
        return None
    def add_children(self, st, b, r):
        g = self.gen_depth; bb = self.bb; o = self.orientation
        sel = r.next_int(4)
        ry = lambda: bb.y0 - 1 + r.next_int(3)
        if o == S:
            if sel <= 1: gen_add(st, b, r, bb.x0, ry(), bb.z1 + 1, o, g)
            elif sel == 2: gen_add(st, b, r, bb.x0 - 1, ry(), bb.z1 - 3, W, g)
            else: gen_add(st, b, r, bb.x1 + 1, ry(), bb.z1 - 3, E, g)
        elif o == W:
            if sel <= 1: gen_add(st, b, r, bb.x0 - 1, ry(), bb.z0, o, g)
            elif sel == 2: gen_add(st, b, r, bb.x0, ry(), bb.z0 - 1, N, g)
            else: gen_add(st, b, r, bb.x0, ry(), bb.z1 + 1, S, g)
        elif o == E:
            if sel <= 1: gen_add(st, b, r, bb.x1 + 1, ry(), bb.z0, o, g)
            elif sel == 2: gen_add(st, b, r, bb.x1 - 3, ry(), bb.z0 - 1, N, g)
            else: gen_add(st, b, r, bb.x1 - 3, ry(), bb.z1 + 1, S, g)
        else:
            if sel <= 1: gen_add(st, b, r, bb.x0, ry(), bb.z0 - 1, o, g)
            elif sel == 2: gen_add(st, b, r, bb.x0 - 1, ry(), bb.z0, W, g)
            else: gen_add(st, b, r, bb.x1 + 1, ry(), bb.z0, E, g)
        if g >= 8:
            return
        if o in (N, S):
            z = bb.z0 + 3
            while z + 3 <= bb.z1:
                s = r.next_int(5)
                if s == 0: gen_add(st, b, r, bb.x0 - 1, bb.y0, z, W, g + 1)
                elif s == 1: gen_add(st, b, r, bb.x1 + 1, bb.y0, z, E, g + 1)
                z += 5
        else:
            x = bb.x0 + 3
            while x + 3 <= bb.x1:
                s = r.next_int(5)
                if s == 0: gen_add(st, b, r, x, bb.y0, bb.z0 - 1, N, g + 1)
                elif s == 1: gen_add(st, b, r, x, bb.y0, bb.z1 + 1, S, g + 1)
                x += 5
    def chest(self, lv, r, x, y, z, loot):
        p = self.wpos(x, y, z)
        if is_air(lv.get(*p)) and not is_air(lv.get(p[0], p[1] - 1, p[2])):
            self.place(lv, "rail[shape=%s,waterlogged=false]" % ("north_south" if r.next_bool() else "east_west"), x, y, z)
            n = tag.Compound({"id": tag.String("minecraft:chest_minecart"), "Pos": tag.List[tag.Double]([tag.Double(p[0] + .5), tag.Double(p[1] + .5), tag.Double(p[2] + .5)]),
                              "Motion": tag.List[tag.Double]([tag.Double(0)] * 3), "Rotation": tag.List[tag.Float]([tag.Float(0), tag.Float(0)]),
                              "LootTable": tag.String("minecraft:" + loot), "LootTableSeed": tag.Long(r.next_long())})
            lv.W.add_entity(n, p[0] + .5, p[2] + .5)
            return True
        return False
    def web(self, lv, r, prob, x, y, z):
        if self.is_interior(lv, x, y, z) and r.next_float() < prob:
            px, py, pz = self.wpos(x, y, z); n = 0
            for d in ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0)):
                if solid_render(lv.get(px + d[0], py + d[1], pz + d[2])):
                    n += 1
                    if n >= 2:
                        self.place(lv, "cobweb", x, y, z); return
    def support(self, lv, r, x0, y0, z, y1, x1):
        if not self.supporting(lv, x0, x1, y1, z):
            return
        self.box(lv, x0, y0, z, x0, y1 - 1, z, fence(self.fence, west=1), CA)
        self.box(lv, x1, y0, z, x1, y1 - 1, z, fence(self.fence, east=1), CA)
        if r.next_int(4) == 0:
            self.box(lv, x0, y1, z, x0, y1, z, self.planks, CA); self.box(lv, x1, y1, z, x1, y1, z, self.planks, CA)
        else:
            self.box(lv, x0, y1, z, x1, y1, z, self.planks, CA)
            self.maybe_block(lv, r, 0.05, x0 + 1, y1, z - 1, "wall_torch[facing=south]")
            self.maybe_block(lv, r, 0.05, x0 + 1, y1, z + 1, "wall_torch[facing=north]")
    def pillar(self, lv, x, y, z):
        p = self.wpos(x, y, z)
        wy = p[1]; dist = 1; below = above = True
        while below or above:
            if below:
                s = lv.get(p[0], wy - dist, p[2])
                empty = replaceable(s) and not s.startswith("lava")
                if not empty and sturdy_up(s):
                    for yy in range(wy - dist + 1, wy):
                        lv.set(p[0], yy, p[2], self.wood)
                    return
                below = dist <= 20 and empty and wy - dist > -63
            if above:
                s = lv.get(p[0], wy + dist, p[2])
                empty = replaceable(s)
                if not empty and solid_render(s) and not falling(s):
                    lv.set(p[0], wy + 1, p[2], fence(self.fence))
                    for yy in range(wy + 2, wy + dist):
                        lv.set(p[0], yy, p[2], "iron_chain[axis=y,waterlogged=false]")
                    return
                above = dist <= 50 and empty and wy + dist < 319
            dist += 1
    def post(self, lv, r):
        if self.invalid(lv):
            return
        L = self.num * 5 - 1
        self.box(lv, 0, 0, 0, 2, 1, L, CA, CA)
        self.maybe_box(lv, r, 0.8, 0, 2, 0, 2, 2, L, CA, CA, False, False)
        if self.spider:
            self.maybe_box(lv, r, 0.6, 0, 0, 0, 2, 1, L, "cobweb", CA, False, True)
        placed_spider = False
        for sec in range(self.num):
            z = 2 + sec * 5
            self.support(lv, r, 0, 0, z, 2, 2)
            for (pr, x, zz) in ((.1, 0, z - 1), (.1, 2, z - 1), (.1, 0, z + 1), (.1, 2, z + 1), (.05, 0, z - 2), (.05, 2, z - 2), (.05, 0, z + 2), (.05, 2, z + 2)):
                self.web(lv, r, pr, x, 2, zz)
            if r.next_int(100) == 0:
                self.chest(lv, r, 2, 0, z - 1, "chests/abandoned_mineshaft")
            if r.next_int(100) == 0:
                self.chest(lv, r, 0, 0, z + 1, "chests/abandoned_mineshaft")
            if not self.spider or placed_spider:
                continue
            nz = z - 1 + r.next_int(3)
            if not self.is_interior(lv, 1, 0, nz):
                continue
            placed_spider = True
            p = self.wpos(1, 0, nz)
            lv.set(*p, "spawner"); lv.set_be(*p, "mob_spawner", spawner_nbt("cave_spider"))
        for x in range(3):
            for z in range(L + 1):
                self.set_planks(lv, x, -1, z)
        for zz in ([2] + ([L - 2] if self.num > 1 else [])):
            for x in (0, 2):
                if self.get(lv, x, -1, zz).split("[")[0] == self.planks:
                    self.pillar(lv, x, -1, zz)
        if self.rails:
            for z in range(L + 1):
                fl = self.get(lv, 1, -1, z)
                if is_air(fl) or not solid_render(fl):
                    continue
                pr = 0.7 if self.is_interior(lv, 1, 0, z) else 0.9
                self.maybe_block(lv, r, pr, 1, 0, z, "rail[shape=north_south,waterlogged=false]")

class Room(MSPiece):
    TYPE = "MSRoom"
    def __init__(self, depth, r, west, north, typ):
        box = BB(west, 50, north, west + 7 + r.next_int(6), 54 + r.next_int(6), north + 7 + r.next_int(6))
        super().__init__(depth, box, typ)
        self.entrances = []
    def extra_nbt(self):
        e = super().extra_nbt(); e["Entrances"] = tag.List[tag.IntArray]([tag.IntArray(b.ints()) for b in self.entrances]); return e
    def add_children(self, st, b, r):
        g = self.gen_depth; bb = self.bb
        hs = bb.ys() - 4
        if hs <= 0: hs = 1
        def run(span, f):
            pos = 0
            while pos < span:
                pos += r.next_int(span)
                if pos + 3 > span:
                    break
                f(pos); pos += 4
        def north(pos):
            c = gen_add(st, b, r, bb.x0 + pos, bb.y0 + r.next_int(hs) + 1, bb.z0 - 1, N, g)
            if c: self.entrances.append(BB(c.bb.x0, c.bb.y0, bb.z0, c.bb.x1, c.bb.y1, bb.z0 + 1))
        def south(pos):
            c = gen_add(st, b, r, bb.x0 + pos, bb.y0 + r.next_int(hs) + 1, bb.z1 + 1, S, g)
            if c: self.entrances.append(BB(c.bb.x0, c.bb.y0, bb.z1 - 1, c.bb.x1, c.bb.y1, bb.z1))
        def west(pos):
            c = gen_add(st, b, r, bb.x0 - 1, bb.y0 + r.next_int(hs) + 1, bb.z0 + pos, W, g)
            if c: self.entrances.append(BB(bb.x0, c.bb.y0, c.bb.z0, bb.x0 + 1, c.bb.y1, c.bb.z1))
        def east(pos):
            c = gen_add(st, b, r, bb.x1 + 1, bb.y0 + r.next_int(hs) + 1, bb.z0 + pos, E, g)
            if c: self.entrances.append(BB(bb.x1 - 1, c.bb.y0, c.bb.z0, bb.x1, c.bb.y1, c.bb.z1))
        run(bb.xs(), north); run(bb.xs(), south); run(bb.zs(), west); run(bb.zs(), east)
    def post(self, lv, r):
        if self.invalid(lv):
            return
        bb = self.bb
        self.box(lv, bb.x0, bb.y0 + 1, bb.z0, bb.x1, min(bb.y0 + 3, bb.y1), bb.z1, CA, CA)
        for e in self.entrances:
            self.box(lv, e.x0, e.y1 - 2, e.z0, e.x1, e.y1, e.z1, CA, CA)
        self.upper_half_sphere(lv, bb.x0, bb.y0 + 4, bb.z0, bb.x1, bb.y1, bb.z1, CA, False)
        # vanilla rooms keep their dirt floor (MineShaftRoom places nothing at y0)

def place(lv, seed, cx, cz, typ="normal", sid="mineshaft"):
    r = JRandom(); r.set_large_feature_seed(seed, cx, cz)
    r.next_double()
    b = Builder()
    room = Room(0, r, cx * 16 + 2, cz * 16 + 2, typ)
    b.add(room); room.add_children(room, b, r)
    if typ == "mesa":
        bb = b.bbox(); c = bb.center()
        surf = lv.first_free(c[0], c[2])
        ty = 63 if surf <= 63 else r.next_int_between(63, surf)
        dy = ty - c[1]
        for p in b.pieces:
            p.bb.move(0, dy, 0)
            for e in getattr(p, "entrances", []):
                e.move(0, dy, 0)
    else:
        bb = b.bbox()
        maxy = 63 - 10; y1 = bb.ys() + (-64) + 1
        if y1 < maxy:
            y1 += r.next_int(maxy - y1)
        dy = y1 - bb.y1
        for p in b.pieces:
            p.bb.move(0, dy, 0)
            for e in getattr(p, "entrances", []):
                e.move(0, dy, 0)
    dr = JRandom(); dr.set_decoration_seed(seed, cx * 16, cz * 16)
    for p in b.pieces:
        p.post(lv, dr)
    bb = b.bbox()
    lv.add_start("minecraft:" + sid, cx, cz, [p.nbt() for p in b.pieces], bb)
    return b.pieces, bb
