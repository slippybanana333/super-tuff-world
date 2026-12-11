"""Stronghold: StrongholdPieces + StrongholdStructure (Minecraft 26.4), ported 1:1 to Python."""
from core import *
import jrand

CAVE = "cave_air"
SB = "stone_bricks"
SLAB = "smooth_stone_slab[type=bottom,waterlogged=false]"

def smooth_stone(r, x, y, z, edge):
    if not edge:
        return CAVE
    s = r.next_float()
    return "cracked_stone_bricks" if s < 0.2 else "mossy_stone_bricks" if s < 0.5 else "infested_stone_bricks" if s < 0.55 else SB

def torch(d): return f"wall_torch[facing={d}]"
def bars(**k):
    return "iron_bars[" + ",".join(f"{d}={'true' if k.get(d) else 'false'}" for d in ("east", "north", "south", "west")) + ",waterlogged=false]"
def fence(**k):
    return "oak_fence[" + ",".join(f"{d}={'true' if k.get(d) else 'false'}" for d in ("east", "north", "south", "west")) + ",waterlogged=false]"
OPENING, WOOD_DOOR, GRATES, IRON_DOOR = "OPENING", "WOOD_DOOR", "GRATES", "IRON_DOOR"

class PW:
    def __init__(self, cls, weight, maxc, mindepth=None):
        self.cls = cls; self.weight = weight; self.max = maxc; self.count = 0; self.mindepth = mindepth
    def do_place(self, depth):
        ok = self.max == 0 or self.count < self.max
        return ok and (self.mindepth is None or depth > self.mindepth)
    def valid(self):
        return self.max == 0 or self.count < self.max

class Gen:
    """per-structure generation state (the static fields of StrongholdPieces)"""
    def __init__(self):
        self.weights = [PW(Straight, 40, 0), PW(PrisonHall, 5, 5), PW(LeftTurn, 20, 0), PW(RightTurn, 20, 0),
                        PW(RoomCrossing, 10, 6), PW(StraightStairsDown, 5, 5), PW(StairsDown, 5, 5), PW(FiveCrossing, 5, 4),
                        PW(ChestCorridor, 5, 4), PW(Library, 10, 2, 4), PW(PortalRoom, 20, 1, 5)]
        self.current = list(self.weights); self.imposed = None; self.total = 0
    def update(self):
        anyp = False; self.total = 0
        for p in self.current:
            if p.max > 0 and p.count < p.max:
                anyp = True
            self.total += p.weight
        return anyp

def make_piece(G, cls, b, r, fx, fy, fz, d, depth):
    if cls is PortalRoom:
        return PortalRoom.create(b, fx, fy, fz, d, depth)
    return cls.create(b, r, fx, fy, fz, d, depth)

def from_small_door(G, start, b, r, fx, fy, fz, d, depth):
    if not G.update():
        return None
    if G.imposed is not None:
        p = make_piece(G, G.imposed, b, r, fx, fy, fz, d, depth)
        G.imposed = None
        if p is not None:
            return p
    attempts = 0
    while attempts < 5:
        attempts += 1
        sel = r.next_int(G.total)
        for pw in G.current:
            sel -= pw.weight
            if sel >= 0:
                continue
            if not pw.do_place(depth) or pw is start.previous:
                break
            p = make_piece(G, pw.cls, b, r, fx, fy, fz, d, depth)
            if p is None:
                continue
            pw.count += 1
            start.previous = pw
            if not pw.valid():
                G.current.remove(pw)
            return p
    box = FillerCorridor.find_box(b, r, fx, fy, fz, d)
    if box is not None and box.y0 > 1:
        return FillerCorridor(depth, box, d)
    return None

def generate_and_add(G, start, b, r, fx, fy, fz, d, depth):
    if depth > 50:
        return None
    if abs(fx - start.bb.x0) > 112 or abs(fz - start.bb.z0) > 112:
        return None
    p = from_small_door(G, start, b, r, fx, fy, fz, d, depth + 1)
    if p is not None:
        b.add(p); start.pending.append(p)
    return p

class SHPiece(Piece):
    def __init__(self, gen_depth, box, orientation=None):
        super().__init__(gen_depth, box, orientation)
        self.entry = OPENING
    def extra_nbt(self):
        return {"EntryDoor": tag.String(self.entry)}
    def random_door(self, r):
        s = r.next_int(5)
        return {2: WOOD_DOOR, 3: GRATES, 4: IRON_DOOR}.get(s, OPENING)
    @staticmethod
    def ok(box):
        return box.y0 > 10
    def small_door(self, lv, r, kind, fx, fy, fz):
        if kind == OPENING:
            self.box(lv, fx, fy, fz, fx + 2, fy + 2, fz, CAVE, CAVE)
        elif kind == WOOD_DOOR:
            for (x, y) in ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0)):
                self.place(lv, SB, fx + x, fy + y, fz)
            self.place(lv, "oak_door[facing=north,half=lower,hinge=left,open=false,powered=false]", fx + 1, fy, fz)
            self.place(lv, "oak_door[facing=north,half=upper,hinge=left,open=false,powered=false]", fx + 1, fy + 1, fz)
        elif kind == GRATES:
            self.place(lv, CAVE, fx + 1, fy, fz); self.place(lv, CAVE, fx + 1, fy + 1, fz)
            self.place(lv, bars(west=1), fx, fy, fz); self.place(lv, bars(west=1), fx, fy + 1, fz)
            self.place(lv, bars(east=1, west=1), fx, fy + 2, fz); self.place(lv, bars(east=1, west=1), fx + 1, fy + 2, fz)
            self.place(lv, bars(east=1, west=1), fx + 2, fy + 2, fz)
            self.place(lv, bars(east=1), fx + 2, fy + 1, fz); self.place(lv, bars(east=1), fx + 2, fy, fz)
        elif kind == IRON_DOOR:
            for (x, y) in ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0)):
                self.place(lv, SB, fx + x, fy + y, fz)
            self.place(lv, "iron_door[facing=north,half=lower,hinge=left,open=false,powered=false]", fx + 1, fy, fz)
            self.place(lv, "iron_door[facing=north,half=upper,hinge=left,open=false,powered=false]", fx + 1, fy + 1, fz)
            self.place(lv, "stone_button[face=wall,facing=north,powered=false]", fx + 2, fy + 1, fz + 1)
            self.place(lv, "stone_button[face=wall,facing=south,powered=false]", fx + 2, fy + 1, fz - 1)
    def child_fwd(self, G, start, b, r, xo, yo):
        o = self.orientation; B = self.bb
        if o == N: return generate_and_add(G, start, b, r, B.x0 + xo, B.y0 + yo, B.z0 - 1, o, self.gen_depth)
        if o == S: return generate_and_add(G, start, b, r, B.x0 + xo, B.y0 + yo, B.z1 + 1, o, self.gen_depth)
        if o == W: return generate_and_add(G, start, b, r, B.x0 - 1, B.y0 + yo, B.z0 + xo, o, self.gen_depth)
        if o == E: return generate_and_add(G, start, b, r, B.x1 + 1, B.y0 + yo, B.z0 + xo, o, self.gen_depth)
    def child_left(self, G, start, b, r, yo, zo):
        o = self.orientation; B = self.bb
        if o in (N, S): return generate_and_add(G, start, b, r, B.x0 - 1, B.y0 + yo, B.z0 + zo, W, self.gen_depth)
        if o in (W, E): return generate_and_add(G, start, b, r, B.x0 + zo, B.y0 + yo, B.z0 - 1, N, self.gen_depth)
    def child_right(self, G, start, b, r, yo, zo):
        o = self.orientation; B = self.bb
        if o in (N, S): return generate_and_add(G, start, b, r, B.x1 + 1, B.y0 + yo, B.z0 + zo, E, self.gen_depth)
        if o in (W, E): return generate_and_add(G, start, b, r, B.x0 + zo, B.y0 + yo, B.z1 + 1, S, self.gen_depth)
    def add_children(self, G, start, b, r):
        pass

class Straight(SHPiece):
    TYPE = "SHS"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r)
        self.left = r.next_int(2) == 0; self.right = r.next_int(2) == 0
    def extra_nbt(self):
        return {**super().extra_nbt(), "Left": tag.Byte(self.left), "Right": tag.Byte(self.right)}
    def add_children(self, G, start, b, r):
        self.child_fwd(G, start, b, r, 1, 1)
        if self.left: self.child_left(G, start, b, r, 1, 2)
        if self.right: self.child_right(G, start, b, r, 1, 2)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -1, 0, 5, 5, 7, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        self.box_sel(lv, 0, 0, 0, 4, 4, 6, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 1, 0); self.small_door(lv, r, OPENING, 1, 1, 6)
        self.maybe_block(lv, r, 0.1, 1, 2, 1, torch(E)); self.maybe_block(lv, r, 0.1, 3, 2, 1, torch(W))
        self.maybe_block(lv, r, 0.1, 1, 2, 5, torch(E)); self.maybe_block(lv, r, 0.1, 3, 2, 5, torch(W))
        if self.left: self.box(lv, 0, 1, 2, 0, 3, 4, CAVE, CAVE)
        if self.right: self.box(lv, 4, 1, 2, 4, 3, 4, CAVE, CAVE)

class PrisonHall(SHPiece):
    TYPE = "SHPH"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r)
    def add_children(self, G, start, b, r):
        self.child_fwd(G, start, b, r, 1, 1)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -1, 0, 9, 5, 11, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        self.box_sel(lv, 0, 0, 0, 8, 4, 10, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 1, 0)
        self.box(lv, 1, 1, 10, 3, 3, 10, CAVE, CAVE)
        for z in (1, 3, 7, 9):
            self.box_sel(lv, 4, 1, z, 4, 3, z, False, r, smooth_stone)
        for y in range(1, 4):
            self.place(lv, bars(north=1, south=1), 4, y, 4)
            self.place(lv, bars(north=1, south=1, east=1), 4, y, 5)
            self.place(lv, bars(north=1, south=1), 4, y, 6)
            for x in (5, 6, 7):
                self.place(lv, bars(west=1, east=1), x, y, 5)
        self.place(lv, bars(north=1, south=1), 4, 3, 2); self.place(lv, bars(north=1, south=1), 4, 3, 8)
        for z in (2, 8):
            self.place(lv, "iron_door[facing=west,half=lower,hinge=left,open=false,powered=false]", 4, 1, z)
            self.place(lv, "iron_door[facing=west,half=upper,hinge=left,open=false,powered=false]", 4, 2, z)

class Turn(SHPiece):
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -1, 0, 5, 5, 5, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None

class LeftTurn(Turn):
    TYPE = "SHLT"
    def add_children(self, G, start, b, r):
        if self.orientation in (N, E): self.child_left(G, start, b, r, 1, 1)
        else: self.child_right(G, start, b, r, 1, 1)
    def post(self, lv, r):
        self.box_sel(lv, 0, 0, 0, 4, 4, 4, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 1, 0)
        if self.orientation in (N, E): self.box(lv, 0, 1, 1, 0, 3, 3, CAVE, CAVE)
        else: self.box(lv, 4, 1, 1, 4, 3, 3, CAVE, CAVE)

class RightTurn(Turn):
    TYPE = "SHRT"
    def add_children(self, G, start, b, r):
        if self.orientation in (N, E): self.child_right(G, start, b, r, 1, 1)
        else: self.child_left(G, start, b, r, 1, 1)
    def post(self, lv, r):
        self.box_sel(lv, 0, 0, 0, 4, 4, 4, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 1, 0)
        if self.orientation in (N, E): self.box(lv, 4, 1, 1, 4, 3, 3, CAVE, CAVE)
        else: self.box(lv, 0, 1, 1, 0, 3, 3, CAVE, CAVE)

class RoomCrossing(SHPiece):
    TYPE = "SHRC"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r); self.type = r.next_int(5)
    def extra_nbt(self):
        return {**super().extra_nbt(), "Type": tag.Int(self.type)}
    def add_children(self, G, start, b, r):
        self.child_fwd(G, start, b, r, 4, 1); self.child_left(G, start, b, r, 1, 4); self.child_right(G, start, b, r, 1, 4)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -4, -1, 0, 11, 7, 11, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        P = self.place
        self.box_sel(lv, 0, 0, 0, 10, 6, 10, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 4, 1, 0)
        self.box(lv, 4, 1, 10, 6, 3, 10, CAVE, CAVE); self.box(lv, 0, 1, 4, 0, 3, 6, CAVE, CAVE); self.box(lv, 10, 1, 4, 10, 3, 6, CAVE, CAVE)
        if self.type == 0:
            for y in (1, 2, 3): P(lv, SB, 5, y, 5)
            P(lv, torch(W), 4, 3, 5); P(lv, torch(E), 6, 3, 5); P(lv, torch(S), 5, 3, 4); P(lv, torch(N), 5, 3, 6)
            for (x, z) in ((4, 4), (4, 5), (4, 6), (6, 4), (6, 5), (6, 6), (5, 4), (5, 6)):
                P(lv, SLAB, x, 1, z)
        elif self.type == 1:
            for i in range(5):
                P(lv, SB, 3, 1, 3 + i); P(lv, SB, 7, 1, 3 + i); P(lv, SB, 3 + i, 1, 3); P(lv, SB, 3 + i, 1, 7)
            for y in (1, 2, 3): P(lv, SB, 5, y, 5)
            P(lv, "water[level=0]", 5, 4, 5)
        elif self.type == 2:
            C = "cobblestone"
            for z in range(1, 10): P(lv, C, 1, 3, z); P(lv, C, 9, 3, z)
            for x in range(1, 10): P(lv, C, x, 3, 1); P(lv, C, x, 3, 9)
            for (x, y, z) in ((5, 1, 4), (5, 1, 6), (5, 3, 4), (5, 3, 6), (4, 1, 5), (6, 1, 5), (4, 3, 5), (6, 3, 5)):
                P(lv, C, x, y, z)
            for y in (1, 2, 3):
                for (x, z) in ((4, 4), (6, 4), (4, 6), (6, 6)): P(lv, C, x, y, z)
            P(lv, "wall_torch[facing=north]", 5, 3, 5)
            for z in range(2, 9):
                P(lv, "oak_planks", 2, 3, z); P(lv, "oak_planks", 3, 3, z)
                if z <= 3 or z >= 7:
                    for x in (4, 5, 6): P(lv, "oak_planks", x, 3, z)
                P(lv, "oak_planks", 7, 3, z); P(lv, "oak_planks", 8, 3, z)
            for y in (1, 2, 3): P(lv, "ladder[facing=west,waterlogged=false]", 9, y, 3)
            self.chest(lv, r, 3, 4, 8, "chests/stronghold_crossing")

class StraightStairsDown(SHPiece):
    TYPE = "SHSSD"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r)
    def add_children(self, G, start, b, r):
        self.child_fwd(G, start, b, r, 1, 1)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -7, 0, 5, 11, 8, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        self.box_sel(lv, 0, 0, 0, 4, 10, 7, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 7, 0); self.small_door(lv, r, OPENING, 1, 1, 7)
        st = "cobblestone_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]"
        for i in range(6):
            for x in (1, 2, 3): self.place(lv, st, x, 6 - i, 1 + i)
            if i < 5:
                for x in (1, 2, 3): self.place(lv, SB, x, 5 - i, 1 + i)

class StairsDown(SHPiece):
    TYPE = "SHSD"
    def __init__(self, depth, r, box, d, source=False):
        super().__init__(depth, box, d); self.source = source
        self.entry = OPENING if source else self.random_door(r)
    def extra_nbt(self):
        return {**super().extra_nbt(), "Source": tag.Byte(self.source)}
    def add_children(self, G, start, b, r):
        if self.source:
            G.imposed = FiveCrossing
        self.child_fwd(G, start, b, r, 1, 1)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -7, 0, 5, 11, 5, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        P = self.place
        self.box_sel(lv, 0, 0, 0, 4, 10, 4, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 7, 0); self.small_door(lv, r, OPENING, 1, 1, 4)
        for (s, x, y, z) in ((SB, 2, 6, 1), (SB, 1, 5, 1), (SLAB, 1, 6, 1), (SB, 1, 5, 2), (SB, 1, 4, 3), (SLAB, 1, 5, 3),
                             (SB, 2, 4, 3), (SB, 3, 3, 3), (SLAB, 3, 4, 3), (SB, 3, 3, 2), (SB, 3, 2, 1), (SLAB, 3, 3, 1),
                             (SB, 2, 2, 1), (SB, 1, 1, 1), (SLAB, 1, 2, 1), (SB, 1, 1, 2), (SLAB, 1, 1, 3)):
            P(lv, s, x, y, z)

class StartPiece(StairsDown):
    TYPE = "SHStart"
    def __init__(self, r, west, north):
        d = rand_dir(r)
        Piece.__init__(self, 0, make_box(west, 64, north, d, 5, 11, 5), d)
        self.source = True; self.entry = OPENING
        self.previous = None; self.portal = None; self.pending = []

class FiveCrossing(SHPiece):
    TYPE = "SH5C"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r)
        self.ll = r.next_bool(); self.lh = r.next_bool(); self.rl = r.next_bool(); self.rh = r.next_int(3) > 0
    def extra_nbt(self):
        return {**super().extra_nbt(), "leftLow": tag.Byte(self.ll), "leftHigh": tag.Byte(self.lh),
                "rightLow": tag.Byte(self.rl), "rightHigh": tag.Byte(self.rh)}
    def add_children(self, G, start, b, r):
        a, c = 3, 5
        if self.orientation in (W, N):
            a, c = 8 - a, 8 - c
        self.child_fwd(G, start, b, r, 5, 1)
        if self.ll: self.child_left(G, start, b, r, a, 1)
        if self.lh: self.child_left(G, start, b, r, c, 7)
        if self.rl: self.child_right(G, start, b, r, a, 1)
        if self.rh: self.child_right(G, start, b, r, c, 7)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -4, -3, 0, 10, 9, 11, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        bx = self.box; ss = lambda *a: self.box_sel(lv, *a, False, r, smooth_stone)
        self.box_sel(lv, 0, 0, 0, 9, 8, 10, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 4, 3, 0)
        if self.ll: bx(lv, 0, 3, 1, 0, 5, 3, CAVE, CAVE)
        if self.rl: bx(lv, 9, 3, 1, 9, 5, 3, CAVE, CAVE)
        if self.lh: bx(lv, 0, 5, 7, 0, 7, 9, CAVE, CAVE)
        if self.rh: bx(lv, 9, 5, 7, 9, 7, 9, CAVE, CAVE)
        bx(lv, 5, 1, 10, 7, 3, 10, CAVE, CAVE)
        ss(1, 2, 1, 8, 2, 6); ss(4, 1, 5, 4, 4, 9); ss(8, 1, 5, 8, 4, 9); ss(1, 4, 7, 3, 4, 9); ss(1, 3, 5, 3, 3, 6)
        bx(lv, 1, 3, 4, 3, 3, 4, SLAB, SLAB); bx(lv, 1, 4, 6, 3, 4, 6, SLAB, SLAB)
        ss(5, 1, 7, 7, 1, 8)
        bx(lv, 5, 1, 9, 7, 1, 9, SLAB, SLAB); bx(lv, 5, 2, 7, 7, 2, 7, SLAB, SLAB)
        bx(lv, 4, 5, 7, 4, 5, 9, SLAB, SLAB); bx(lv, 8, 5, 7, 8, 5, 9, SLAB, SLAB)
        dbl = "smooth_stone_slab[type=double,waterlogged=false]"
        bx(lv, 5, 5, 7, 7, 5, 9, dbl, dbl)
        self.place(lv, torch(S), 6, 5, 6)

class ChestCorridor(SHPiece):
    TYPE = "SHCC"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r); self.has_chest = False
    def extra_nbt(self):
        return {**super().extra_nbt(), "Chest": tag.Byte(self.has_chest)}
    def add_children(self, G, start, b, r):
        self.child_fwd(G, start, b, r, 1, 1)
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -1, -1, 0, 5, 5, 7, d)
        return cls(depth, r, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        bs = "stone_brick_slab[type=bottom,waterlogged=false]"
        self.box_sel(lv, 0, 0, 0, 4, 4, 6, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 1, 1, 0); self.small_door(lv, r, OPENING, 1, 1, 6)
        self.box(lv, 3, 1, 2, 3, 1, 4, SB, SB)
        for (x, y, z) in ((3, 1, 1), (3, 1, 5), (3, 2, 2), (3, 2, 4), (2, 1, 2), (2, 1, 3), (2, 1, 4)):
            self.place(lv, bs, x, y, z)
        if not self.has_chest:
            self.has_chest = True
            self.chest(lv, r, 3, 2, 3, "chests/stronghold_corridor")

class Library(SHPiece):
    TYPE = "SHLi"
    def __init__(self, depth, r, box, d):
        super().__init__(depth, box, d); self.entry = self.random_door(r); self.tall = box.ys() > 6
    def extra_nbt(self):
        return {**super().extra_nbt(), "Tall": tag.Byte(self.tall)}
    @classmethod
    def create(cls, b, r, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -4, -1, 0, 14, 11, 15, d)
        if not (cls.ok(box) and b.collision(box) is None):
            box = orient_box(fx, fy, fz, -4, -1, 0, 14, 6, 15, d)
            if not (cls.ok(box) and b.collision(box) is None):
                return None
        return cls(depth, r, box, d)
    def post(self, lv, r):
        P = self.place; bx = self.box; OP = "oak_planks"; BS = "bookshelf"
        h = 11 if self.tall else 6
        self.box_sel(lv, 0, 0, 0, 13, h - 1, 14, True, r, smooth_stone)
        self.small_door(lv, r, self.entry, 4, 1, 0)
        self.maybe_box(lv, r, 0.07, 2, 1, 1, 11, 4, 13, "cobweb", "cobweb", False, False)
        for d in range(1, 14):
            if (d - 1) % 4 == 0:
                bx(lv, 1, 1, d, 1, 4, d, OP, OP); bx(lv, 12, 1, d, 12, 4, d, OP, OP)
                P(lv, torch(E), 2, 3, d); P(lv, torch(W), 11, 3, d)
                if self.tall:
                    bx(lv, 1, 6, d, 1, 9, d, OP, OP); bx(lv, 12, 6, d, 12, 9, d, OP, OP)
                continue
            bx(lv, 1, 1, d, 1, 4, d, BS, BS); bx(lv, 12, 1, d, 12, 4, d, BS, BS)
            if self.tall:
                bx(lv, 1, 6, d, 1, 9, d, BS, BS); bx(lv, 12, 6, d, 12, 9, d, BS, BS)
        for d in range(3, 12, 2):
            bx(lv, 3, 1, d, 4, 3, d, BS, BS); bx(lv, 6, 1, d, 7, 3, d, BS, BS); bx(lv, 9, 1, d, 10, 3, d, BS, BS)
        if self.tall:
            bx(lv, 1, 5, 1, 3, 5, 13, OP, OP); bx(lv, 10, 5, 1, 12, 5, 13, OP, OP)
            bx(lv, 4, 5, 1, 9, 5, 2, OP, OP); bx(lv, 4, 5, 12, 9, 5, 13, OP, OP)
            P(lv, OP, 9, 5, 11); P(lv, OP, 8, 5, 11); P(lv, OP, 9, 5, 10)
            we = fence(west=1, east=1); ns = fence(north=1, south=1)
            bx(lv, 3, 6, 3, 3, 6, 11, ns, ns); bx(lv, 10, 6, 3, 10, 6, 9, ns, ns)
            bx(lv, 4, 6, 2, 9, 6, 2, we, we); bx(lv, 4, 6, 12, 7, 6, 12, we, we)
            P(lv, fence(north=1, east=1), 3, 6, 2); P(lv, fence(south=1, east=1), 3, 6, 12); P(lv, fence(north=1, west=1), 10, 6, 2)
            for i in range(3):
                P(lv, fence(south=1, west=1), 8 + i, 6, 12 - i)
                if i != 2:
                    P(lv, fence(north=1, east=1), 8 + i, 6, 11 - i)
            for y in range(1, 8):
                P(lv, "ladder[facing=south,waterlogged=false]", 10, y, 13)
            P(lv, fence(east=1), 6, 9, 7); P(lv, fence(west=1), 7, 9, 7)
            P(lv, fence(east=1), 6, 8, 7); P(lv, fence(west=1), 7, 8, 7)
            P(lv, fence(north=1, south=1, west=1, east=1), 6, 7, 7); P(lv, fence(north=1, south=1, west=1, east=1), 7, 7, 7)
            P(lv, fence(east=1), 5, 7, 7); P(lv, fence(west=1), 8, 7, 7)
            P(lv, fence(east=1, north=1), 6, 7, 6); P(lv, fence(east=1, south=1), 6, 7, 8)
            P(lv, fence(west=1, north=1), 7, 7, 6); P(lv, fence(west=1, south=1), 7, 7, 8)
            for (x, z) in ((5, 7), (8, 7), (6, 6), (6, 8), (7, 6), (7, 8)):
                P(lv, "torch", x, 8, z)
        self.chest(lv, r, 3, 3, 5, "chests/stronghold_library")
        if self.tall:
            P(lv, CAVE, 12, 9, 1)
            self.chest(lv, r, 12, 8, 1, "chests/stronghold_library")

class PortalRoom(SHPiece):
    TYPE = "SHPR"
    def __init__(self, depth, box, d):
        super().__init__(depth, box, d); self.mob = False
    def extra_nbt(self):
        return {**super().extra_nbt(), "Mob": tag.Byte(self.mob)}
    def add_children(self, G, start, b, r):
        if start is not None:
            start.portal = self
    @classmethod
    def create(cls, b, fx, fy, fz, d, depth):
        box = orient_box(fx, fy, fz, -4, -1, 0, 11, 8, 16, d)
        return cls(depth, box, d) if cls.ok(box) and b.collision(box) is None else None
    def post(self, lv, r):
        P = self.place; bx = self.box; ss = lambda *a: self.box_sel(lv, *a, False, r, smooth_stone)
        LAVA = "lava[level=0]"
        ss(0, 0, 0, 10, 7, 15)
        self.small_door(lv, r, GRATES, 4, 1, 0)
        ss(1, 6, 1, 1, 6, 14); ss(9, 6, 1, 9, 6, 14); ss(2, 6, 1, 8, 6, 2); ss(2, 6, 14, 8, 6, 14)
        ss(1, 1, 1, 2, 1, 4); ss(8, 1, 1, 9, 1, 4)
        bx(lv, 1, 1, 1, 1, 1, 3, LAVA, LAVA); bx(lv, 9, 1, 1, 9, 1, 3, LAVA, LAVA)
        ss(3, 1, 8, 7, 1, 12)
        bx(lv, 4, 1, 9, 6, 1, 11, LAVA, LAVA)
        nsb = bars(north=1, south=1); web = bars(west=1, east=1)
        for z in range(3, 14, 2):
            bx(lv, 0, 3, z, 0, 4, z, nsb, nsb); bx(lv, 10, 3, z, 10, 4, z, nsb, nsb)
        for x in range(2, 9, 2):
            bx(lv, x, 3, 15, x, 4, 15, web, web)
        st = "stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]"
        ss(4, 1, 5, 6, 1, 7); ss(4, 2, 6, 6, 2, 7); ss(4, 3, 7, 6, 3, 7)
        for x in (4, 5, 6):
            P(lv, st, x, 1, 4); P(lv, st, x, 2, 5); P(lv, st, x, 3, 6)
        eyes = [r.next_float() > 0.9 for _ in range(12)]
        fr = lambda d, e: f"end_portal_frame[eye={'true' if e else 'false'},facing={d}]"
        P(lv, fr(N, eyes[0]), 4, 3, 8); P(lv, fr(N, eyes[1]), 5, 3, 8); P(lv, fr(N, eyes[2]), 6, 3, 8)
        P(lv, fr(S, eyes[3]), 4, 3, 12); P(lv, fr(S, eyes[4]), 5, 3, 12); P(lv, fr(S, eyes[5]), 6, 3, 12)
        P(lv, fr(E, eyes[6]), 3, 3, 9); P(lv, fr(E, eyes[7]), 3, 3, 10); P(lv, fr(E, eyes[8]), 3, 3, 11)
        P(lv, fr(W, eyes[9]), 7, 3, 9); P(lv, fr(W, eyes[10]), 7, 3, 10); P(lv, fr(W, eyes[11]), 7, 3, 11)
        if all(eyes):
            for x in (4, 5, 6):
                for z in (9, 10, 11):
                    P(lv, "end_portal", x, 3, z)
        if not self.mob:
            self.mob = True
            self.spawner(lv, 5, 3, 6, "silverfish")
        self.frame_cells = [self.wpos(x, 3, z) for (x, z) in ((4, 8), (5, 8), (6, 8), (4, 12), (5, 12), (6, 12),
                                                                (3, 9), (3, 10), (3, 11), (7, 9), (7, 10), (7, 11))]

class FillerCorridor(SHPiece):
    TYPE = "SHFC"
    def __init__(self, depth, box, d):
        super().__init__(depth, box, d)
        self.steps = box.zs() if d in (N, S) else box.xs()
    def extra_nbt(self):
        return {**super().extra_nbt(), "Steps": tag.Int(self.steps)}
    @staticmethod
    def find_box(b, r, fx, fy, fz, d):
        box = orient_box(fx, fy, fz, -1, -1, 0, 5, 5, 4, d)
        col = b.collision(box)
        if col is None:
            return None
        if col.bb.y0 == box.y0:
            for depth in (2, 1):
                box = orient_box(fx, fy, fz, -1, -1, 0, 5, 5, depth, d)
                if col.bb.intersects(box):
                    continue
                return orient_box(fx, fy, fz, -1, -1, 0, 5, 5, depth + 1, d)
        return None
    def post(self, lv, r):
        for i in range(self.steps):
            for x in range(5):
                self.place(lv, SB, x, 0, i); self.place(lv, SB, x, 4, i)
            for y in (1, 2, 3):
                self.place(lv, SB, 0, y, i); self.place(lv, SB, 4, y, i)
                for x in (1, 2, 3):
                    self.place(lv, CAVE, x, y, i)

# ------------------------------------------------------------------ StrongholdStructure
def generate(seed, cx, cz, sea_level=63, min_y=-64):
    r = jrand.JRandom(0)
    tries = 0
    while True:
        b = Builder()
        r.set_large_feature_seed(seed + tries, cx, cz); tries += 1
        G = Gen()
        start = StartPiece(r, cx * 16 + 2, cz * 16 + 2)
        b.add(start)
        start.add_children(G, start, b, r)
        while start.pending:
            p = start.pending.pop(r.next_int(len(start.pending)))
            p.add_children(G, start, b, r)
        b.move_below_sea_level(sea_level, min_y, r, 10)
        if b.pieces and start.portal is not None:
            return b.pieces, start, r

def place(lv, seed, cx, cz):
    """generate + build the stronghold at chunk (cx, cz) into canvas lv; returns (pieces, portal room)"""
    pieces, start, _ = generate(seed, cx, cz)
    pr = jrand.JRandom(0); pr.set_decoration_seed(seed, cx * 16, cz * 16)
    for p in pieces:
        p.post(lv, pr)
    bb = Builder(); bb.pieces = pieces
    lv.add_start("minecraft:stronghold", cx, cz, [p.nbt() for p in pieces], bb.bbox())
    return pieces, start.portal
