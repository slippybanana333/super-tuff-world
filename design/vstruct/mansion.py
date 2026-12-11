"""Woodland mansion, ported from WoodlandMansionStructure / WoodlandMansionPieces (Minecraft 26.4, decompiled).
Templates (woodland_mansion/*.nbt) are read from the vanilla jar at run time.
Fix vs the decompiled text: traverseOuterWalls' straight step increments x AND y before the end test
(CFR folded both into one short-circuit condition)."""
import os, sys
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import BB, N, E, S, W, HORIZ, is_air, is_liquid
from jrand import JRandom
import jigsaw as J
import templ as T

STEP = {N: (0, -1), S: (0, 1), W: (-1, 0), E: (1, 0)}
CWD = {N: E, E: S, S: W, W: N}; CCWD = {v: k for k, v in CWD.items()}; OPP = {N: S, S: N, E: W, W: E}
FROM2D = [S, W, N, E]
UP = "up"
ROTS = ("NONE", "CLOCKWISE_90", "CLOCKWISE_180", "COUNTERCLOCKWISE_90")

def rot_dir(rot, d):                  # Rotation.rotate(Direction)
    for _ in range(rot % 4):
        d = CWD[d]
    return d
def rel(p, d, n):                     # BlockPos.relative(direction, n)
    dx, dz = STEP[d]; return (p[0] + dx * n, p[1], p[2] + dz * n)
def above(p, n): return (p[0], p[1] + n, p[2])

class Grid:
    def __init__(self, w, h, out):
        self.width, self.height, self.out = w, h, out
        self.g = [[0] * h for _ in range(w)]
    def set(self, x, y, v):
        if 0 <= x < self.width and 0 <= y < self.height: self.g[x][y] = v
    def setr(self, x0, y0, x1, y1, v):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): self.set(x, y, v)
    def get(self, x, y):
        return self.g[x][y] if 0 <= x < self.width and 0 <= y < self.height else self.out
    def setif(self, x, y, a, v):
        if self.get(x, y) == a: self.set(x, y, v)
    def edgesTo(self, x, y, v):
        return self.get(x - 1, y) == v or self.get(x + 1, y) == v or self.get(x, y + 1) == v or self.get(x, y - 1) == v

def is_house(g, x, y): return g.get(x, y) in (1, 2, 3, 4)

class MansionGrid:
    def __init__(self, r):
        self.r = r
        ex, ey = self.entranceX, self.entranceY = 7, 4
        b = self.baseGrid = Grid(11, 11, 5)
        b.setr(ex, ey, ex + 1, ey + 1, 3)
        b.setr(ex - 1, ey, ex - 1, ey + 1, 2)
        b.setr(ex + 2, ey - 2, ex + 3, ey + 3, 5)
        b.setr(ex + 1, ey - 2, ex + 1, ey - 1, 1)
        b.setr(ex + 1, ey + 2, ex + 1, ey + 3, 1)
        b.set(ex - 1, ey - 1, 1); b.set(ex - 1, ey + 2, 1)
        b.setr(0, 0, 11, 1, 5); b.setr(0, 9, 11, 11, 5)
        self.corridor(b, ex, ey - 2, W, 6); self.corridor(b, ex, ey + 3, W, 6)
        self.corridor(b, ex - 2, ey - 1, W, 3); self.corridor(b, ex - 2, ey + 2, W, 3)
        while self.clean(b): pass
        self.floorRooms = [Grid(11, 11, 5) for _ in range(3)]
        self.identify(b, self.floorRooms[0]); self.identify(b, self.floorRooms[1])
        self.floorRooms[0].setr(ex + 1, ey, ex + 1, ey + 1, 0x800000)
        self.floorRooms[1].setr(ex + 1, ey, ex + 1, ey + 1, 0x800000)
        self.thirdFloorGrid = Grid(b.width, b.height, 5)
        self.third()
        self.identify(self.thirdFloorGrid, self.floorRooms[2])
    def isRoomId(self, g, x, y, floor, rid):
        return (self.floorRooms[floor].get(x, y) & 0xFFFF) == rid
    def dir1x2(self, g, x, y, floor, rid):
        for d in HORIZ:
            if self.isRoomId(g, x + STEP[d][0], y + STEP[d][1], floor, rid): return d
        return None
    def corridor(self, g, x, y, h, depth):
        if depth <= 0: return
        r = self.r
        g.set(x, y, 1)
        g.setif(x + STEP[h][0], y + STEP[h][1], 0, 1)
        for _ in range(8):
            nd = FROM2D[r.next_int(4)]
            if nd == OPP[h] or (nd == E and r.next_bool()): continue
            nx, ny = x + STEP[h][0], y + STEP[h][1]
            if g.get(nx + STEP[nd][0], ny + STEP[nd][1]) != 0 or g.get(nx + STEP[nd][0] * 2, ny + STEP[nd][1] * 2) != 0: continue
            self.corridor(g, nx + STEP[nd][0], ny + STEP[nd][1], nd, depth - 1)
            break
        cw, ccw = CWD[h], CCWD[h]
        hx, hy = STEP[h]; cx, cy = STEP[cw]; kx, ky = STEP[ccw]
        g.setif(x + cx, y + cy, 0, 2); g.setif(x + kx, y + ky, 0, 2)
        g.setif(x + hx + cx, y + hy + cy, 0, 2); g.setif(x + hx + kx, y + hy + ky, 0, 2)
        g.setif(x + hx * 2, y + hy * 2, 0, 2); g.setif(x + cx * 2, y + cy * 2, 0, 2); g.setif(x + kx * 2, y + ky * 2, 0, 2)
    def clean(self, g):
        touched = False
        for y in range(g.height):
            for x in range(g.width):
                if g.get(x, y) != 0: continue
                n = is_house(g, x + 1, y) + is_house(g, x - 1, y) + is_house(g, x, y + 1) + is_house(g, x, y - 1)
                if n >= 3:
                    g.set(x, y, 2); touched = True; continue
                if n != 2: continue
                dg = is_house(g, x + 1, y + 1) + is_house(g, x - 1, y + 1) + is_house(g, x + 1, y - 1) + is_house(g, x - 1, y - 1)
                if dg > 1: continue
                g.set(x, y, 2); touched = True
        return touched
    def third(self):
        r = self.r; t = self.thirdFloorGrid; fl = self.floorRooms[1]
        pot = [(x, y) for y in range(t.height) for x in range(t.width)
               if (fl.get(x, y) & 0xF0000) == 131072 and (fl.get(x, y) & 0x200000) == 0x200000]
        if not pot:
            t.setr(0, 0, t.width, t.height, 5); return
        rx, ry = pot[r.next_int(len(pot))]
        rd = fl.get(rx, ry)
        fl.set(rx, ry, rd | 0x400000)
        d = self.dir1x2(self.baseGrid, rx, ry, 1, rd & 0xFFFF)
        ex, ey = rx + STEP[d][0], ry + STEP[d][1]
        for y in range(t.height):
            for x in range(t.width):
                if not is_house(self.baseGrid, x, y):
                    t.set(x, y, 5); continue
                if x == rx and y == ry:
                    t.set(x, y, 3); continue
                if x != ex or y != ey: continue
                t.set(x, y, 3); self.floorRooms[2].set(x, y, 0x800000)
        pc = [d2 for d2 in HORIZ if t.get(ex + STEP[d2][0], ey + STEP[d2][1]) == 0]
        if not pc:
            t.setr(0, 0, t.width, t.height, 5); fl.set(rx, ry, rd); return
        cd = pc[r.next_int(len(pc))]
        self.corridor(t, ex + STEP[cd][0], ey + STEP[cd][1], cd, 4)
        while self.clean(t): pass
    def identify(self, frm, rg):
        r = self.r
        pos = [(x, y) for y in range(frm.height) for x in range(frm.width) if frm.get(x, y) == 2]
        for i in range(len(pos), 1, -1):
            j = r.next_int(i); pos[i - 1], pos[j] = pos[j], pos[i - 1]
        rid = 10
        for (x, y) in pos:
            if rg.get(x, y) != 0: continue
            x0 = x1 = x; y0 = y1 = y; typ = 65536
            G, F = rg.get, frm.get
            if G(x + 1, y) == 0 and G(x, y + 1) == 0 and G(x + 1, y + 1) == 0 and F(x + 1, y) == 2 and F(x, y + 1) == 2 and F(x + 1, y + 1) == 2:
                x1 += 1; y1 += 1; typ = 262144
            elif G(x - 1, y) == 0 and G(x, y + 1) == 0 and G(x - 1, y + 1) == 0 and F(x - 1, y) == 2 and F(x, y + 1) == 2 and F(x - 1, y + 1) == 2:
                x0 -= 1; y1 += 1; typ = 262144
            elif G(x - 1, y) == 0 and G(x, y - 1) == 0 and G(x - 1, y - 1) == 0 and F(x - 1, y) == 2 and F(x, y - 1) == 2 and F(x - 1, y - 1) == 2:
                x0 -= 1; y0 -= 1; typ = 262144
            elif G(x + 1, y) == 0 and F(x + 1, y) == 2: x1 += 1; typ = 131072
            elif G(x, y + 1) == 0 and F(x, y + 1) == 2: y1 += 1; typ = 131072
            elif G(x - 1, y) == 0 and F(x - 1, y) == 2: x0 -= 1; typ = 131072
            elif G(x, y - 1) == 0 and F(x, y - 1) == 2: y0 -= 1; typ = 131072
            dx = x0 if r.next_bool() else x1
            dy = y0 if r.next_bool() else y1
            flag = 0x200000
            if not frm.edgesTo(dx, dy, 1):
                dx = x1 if dx == x0 else x0
                dy = y1 if dy == y0 else y0
                if not frm.edgesTo(dx, dy, 1):
                    dy = y1 if dy == y0 else y0
                    if not frm.edgesTo(dx, dy, 1):
                        dx = x1 if dx == x0 else x0
                        dy = y1 if dy == y0 else y0
                        if not frm.edgesTo(dx, dy, 1):
                            flag = 0; dx = x0; dy = y0
            for ry in range(y0, y1 + 1):
                for rx in range(x0, x1 + 1):
                    rg.set(rx, ry, (0x100000 | flag | typ | rid) if (rx == dx and ry == dy) else (typ | rid))
            rid += 1

# room template names per floor (FirstFloorRoomCollection / SecondFloorRoomCollection; the third floor = second)
class Floor1:
    def r1x1(s, r): return "1x1_a%d" % (r.next_int(5) + 1)
    def r1x1s(s, r): return "1x1_as%d" % (r.next_int(4) + 1)
    def side(s, r, st): return "1x2_a%d" % (r.next_int(9) + 1)
    def front(s, r, st): return "1x2_b%d" % (r.next_int(5) + 1)
    def secret(s, r): return "1x2_s%d" % (r.next_int(2) + 1)
    def r2x2(s, r): return "2x2_a%d" % (r.next_int(4) + 1)
    def r2x2s(s, r): return "2x2_s1"
class Floor2(Floor1):
    def r1x1(s, r): return "1x1_b%d" % (r.next_int(5) + 1)
    def side(s, r, st): return "1x2_c_stairs" if st else "1x2_c%d" % (r.next_int(4) + 1)
    def front(s, r, st): return "1x2_d_stairs" if st else "1x2_d%d" % (r.next_int(5) + 1)
    def secret(s, r): return "1x2_se%d" % (r.next_int(1) + 1)
    def r2x2(s, r): return "2x2_b%d" % (r.next_int(5) + 1)

class Placer:
    def __init__(self, r):
        self.r = r; self.pieces = []
    def add(self, name, pos, rot, mirror=None):
        self.pieces.append((name, pos, rot % 4, mirror))
    def create(self, origin, rot, m):
        r = self.r
        data = {"pos": origin, "rot": rot, "wall": "wall_flat"}
        self.entrance(data)
        second = {"pos": above(data["pos"], 8), "rot": data["rot"], "wall": "wall_window"}
        base, third = m.baseGrid, m.thirdFloorGrid
        self.sx, self.sy = m.entranceX + 1, m.entranceY + 1
        ex, ey = m.entranceX + 1, m.entranceY
        self.outer(data, base, S, self.sx, self.sy, ex, ey)
        self.outer(second, base, S, self.sx, self.sy, ex, ey)
        td = {"pos": above(data["pos"], 19), "rot": data["rot"], "wall": "wall_window"}
        done = False
        for y in range(third.height):
            if done: break
            for x in range(third.width - 1, -1, -1):
                if done: break
                if not is_house(third, x, y): continue
                td["pos"] = rel(td["pos"], rot_dir(rot, S), 8 + (y - self.sy) * 8)
                td["pos"] = rel(td["pos"], rot_dir(rot, E), (x - self.sx) * 8)
                self.wall(td)
                self.outer(td, third, S, x, y, x, y)
                done = True
        self.roof(above(origin, 16), rot, base, third)
        self.roof(above(origin, 27), rot, third, None)
        cols = [Floor1(), Floor2(), Floor2()]
        for fn in range(3):
            fo = above(origin, 8 * fn + (3 if fn == 2 else 0))
            rooms = m.floorRooms[fn]; grid = third if fn == 2 else base
            sp = "carpet_south_1" if fn == 0 else "carpet_south_2"; wp = "carpet_west_1" if fn == 0 else "carpet_west_2"
            for y in range(grid.height):
                for x in range(grid.width):
                    if grid.get(x, y) != 1: continue
                    p = rel(fo, rot_dir(rot, S), 8 + (y - self.sy) * 8); p = rel(p, rot_dir(rot, E), (x - self.sx) * 8)
                    self.add("corridor_floor", p, rot)
                    if grid.get(x, y - 1) == 1 or rooms.get(x, y - 1) & 0x800000:
                        self.add("carpet_north", above(rel(p, rot_dir(rot, E), 1), 1), rot)
                    if grid.get(x + 1, y) == 1 or rooms.get(x + 1, y) & 0x800000:
                        self.add("carpet_east", above(rel(rel(p, rot_dir(rot, S), 1), rot_dir(rot, E), 5), 1), rot)
                    if grid.get(x, y + 1) == 1 or rooms.get(x, y + 1) & 0x800000:
                        self.add(sp, rel(rel(p, rot_dir(rot, S), 5), rot_dir(rot, W), 1), rot)
                    if grid.get(x - 1, y) != 1 and not (rooms.get(x - 1, y) & 0x800000): continue
                    self.add(wp, rel(rel(p, rot_dir(rot, W), 1), rot_dir(rot, N), 1), rot)
            wallp = "indoors_wall_1" if fn == 0 else "indoors_wall_2"; doorp = "indoors_door_1" if fn == 0 else "indoors_door_2"
            for y in range(grid.height):
                for x in range(grid.width):
                    tfs = fn == 2 and grid.get(x, y) == 3
                    if grid.get(x, y) != 2 and not tfs: continue
                    rd = rooms.get(x, y); rtype = rd & 0xF0000; rid = rd & 0xFFFF
                    tfs = tfs and (rd & 0x800000) == 0x800000
                    dd = []
                    if rd & 0x200000:
                        dd = [d for d in HORIZ if grid.get(x + STEP[d][0], y + STEP[d][1]) == 1]
                    door = None
                    if dd: door = dd[r.next_int(len(dd))]
                    elif rd & 0x100000: door = UP
                    rp = rel(fo, rot_dir(rot, S), 8 + (y - self.sy) * 8); rp = rel(rp, rot_dir(rot, E), -1 + (x - self.sx) * 8)
                    if is_house(grid, x - 1, y) and not m.isRoomId(grid, x - 1, y, fn, rid):
                        self.add(doorp if door == W else wallp, rp, rot)
                    if grid.get(x + 1, y) == 1 and not tfs:
                        self.add(doorp if door == E else wallp, rel(rp, rot_dir(rot, E), 8), rot)
                    if is_house(grid, x, y + 1) and not m.isRoomId(grid, x, y + 1, fn, rid):
                        p = rel(rel(rp, rot_dir(rot, S), 7), rot_dir(rot, E), 7)
                        self.add(doorp if door == S else wallp, p, rot + 1)
                    if grid.get(x, y - 1) == 1 and not tfs:
                        p = rel(rel(rp, rot_dir(rot, N), 1), rot_dir(rot, E), 7)
                        self.add(doorp if door == N else wallp, p, rot + 1)
                    if rtype == 65536:
                        self.room1x1(rp, rot, door, cols[fn]); continue
                    if rtype == 131072 and door is not None:
                        rdir = m.dir1x2(grid, x, y, fn, rid)
                        self.room1x2(rp, rot, rdir, door, cols[fn], (rd & 0x400000) == 0x400000); continue
                    if rtype == 262144 and door is not None and door != UP:
                        rdir = CWD[door]
                        if not m.isRoomId(grid, x + STEP[rdir][0], y + STEP[rdir][1], fn, rid): rdir = OPP[rdir]
                        self.room2x2(rp, rot, rdir, door, cols[fn]); continue
                    if rtype != 262144 or door != UP: continue
                    self.add(cols[fn].r2x2s(r), rel(rp, rot_dir(rot, E), 1), rot)
    def outer(self, data, g, gd, sx, sy, ex, ey):
        x, y = sx, sy; sd = gd
        while True:
            fx, fy = x + STEP[gd][0], y + STEP[gd][1]
            if not is_house(g, fx, fy):
                self.turn(data); gd = CWD[gd]
                if not (x == ex and y == ey and sd == gd): self.wall(data)
            elif is_house(g, fx + STEP[CCWD[gd]][0], fy + STEP[CCWD[gd]][1]):
                self.inner(data); x, y = fx, fy; gd = CCWD[gd]
            else:
                x, y = fx, fy
                if not (x == ex and y == ey and sd == gd): self.wall(data)
            if x == ex and y == ey and sd == gd: break
    def roof(self, ro, rot, g, ab):
        Rs, Re, Rw, Rn = rot_dir(rot, S), rot_dir(rot, E), rot_dir(rot, W), rot_dir(rot, N)
        H = lambda x, y: is_house(g, x, y)
        def P(x, y): return rel(rel(ro, Rs, 8 + (y - self.sy) * 8), Re, (x - self.sx) * 8)
        for y in range(g.height):
            for x in range(g.width):
                isab = ab is not None and is_house(ab, x, y)
                if not H(x, y) or isab: continue
                p = P(x, y)
                self.add("roof", above(p, 3), rot)
                if not H(x + 1, y): self.add("roof_front", rel(p, Re, 6), rot)
                if not H(x - 1, y): self.add("roof_front", rel(rel(p, Re, 0), Rs, 7), rot + 2)
                if not H(x, y - 1): self.add("roof_front", rel(p, Rw, 1), rot + 3)
                if not H(x, y + 1): self.add("roof_front", rel(rel(p, Re, 6), Rs, 6), rot + 1)
        if ab is not None:
            for y in range(g.height):
                for x in range(g.width):
                    if not H(x, y) or not is_house(ab, x, y): continue
                    p = P(x, y)
                    if not H(x + 1, y): self.add("small_wall", rel(p, Re, 7), rot)
                    if not H(x - 1, y): self.add("small_wall", rel(rel(p, Rw, 1), Rs, 6), rot + 2)
                    if not H(x, y - 1): self.add("small_wall", rel(rel(p, Rw, 0), Rn, 1), rot + 3)
                    if not H(x, y + 1): self.add("small_wall", rel(rel(p, Re, 6), Rs, 7), rot + 1)
                    if not H(x + 1, y):
                        if not H(x, y - 1): self.add("small_wall_corner", rel(rel(p, Re, 7), Rn, 2), rot)
                        if not H(x, y + 1): self.add("small_wall_corner", rel(rel(p, Re, 8), Rs, 7), rot + 1)
                    if H(x - 1, y): continue
                    if not H(x, y - 1): self.add("small_wall_corner", rel(rel(p, Rw, 2), Rn, 1), rot + 3)
                    if H(x, y + 1): continue
                    self.add("small_wall_corner", rel(rel(p, Rw, 1), Rs, 8), rot + 2)
        for y in range(g.height):
            for x in range(g.width):
                isab = ab is not None and is_house(ab, x, y)
                if not H(x, y) or isab: continue
                p = P(x, y)
                if not H(x + 1, y):
                    p2 = rel(p, Re, 6)
                    if not H(x, y + 1): self.add("roof_corner", rel(p2, Rs, 6), rot)
                    elif H(x + 1, y + 1): self.add("roof_inner_corner", rel(p2, Rs, 5), rot)
                    if not H(x, y - 1): self.add("roof_corner", p2, rot + 3)
                    elif H(x + 1, y - 1): self.add("roof_inner_corner", rel(rel(p, Re, 9), Rn, 2), rot + 1)
                if H(x - 1, y): continue
                p2 = p
                if not H(x, y + 1): self.add("roof_corner", rel(p2, Rs, 6), rot + 1)
                elif H(x - 1, y + 1): self.add("roof_inner_corner", rel(rel(p2, Rs, 8), Rw, 3), rot + 3)
                if not H(x, y - 1):
                    self.add("roof_corner", p2, rot + 2); continue
                if not H(x - 1, y - 1): continue
                self.add("roof_inner_corner", rel(p2, Rs, 1), rot + 2)
    def entrance(self, data):
        self.add("entrance", rel(data["pos"], rot_dir(data["rot"], W), 9), data["rot"])
        data["pos"] = rel(data["pos"], rot_dir(data["rot"], S), 16)
    def wall(self, data):
        self.add(data["wall"], rel(data["pos"], rot_dir(data["rot"], E), 7), data["rot"])
        data["pos"] = rel(data["pos"], rot_dir(data["rot"], S), 8)
    def turn(self, data):
        rt = data["rot"]
        data["pos"] = rel(data["pos"], rot_dir(rt, S), -1)
        self.add("wall_corner", data["pos"], rt)
        data["pos"] = rel(data["pos"], rot_dir(rt, S), -7)
        data["pos"] = rel(data["pos"], rot_dir(rt, W), -6)
        data["rot"] = (rt + 1) % 4
    def inner(self, data):
        rt = data["rot"]
        data["pos"] = rel(data["pos"], rot_dir(rt, S), 6)
        data["pos"] = rel(data["pos"], rot_dir(rt, E), 8)
        data["rot"] = (rt + 3) % 4
    def room1x1(self, rp, rot, door, col):
        r = self.r; pr = 0
        name = col.r1x1(r)
        if door != E:
            if door == N: pr = 3
            elif door == W: pr = 2
            elif door == S: pr = 1
            else: name = col.r1x1s(r)
        o = zero_pos(1, 0, 0, pr, 7, 7)
        pr = (pr + rot) % 4
        o = rot_pos(o, rot)
        self.add(name, (rp[0] + o[0], rp[1], rp[2] + o[2]), pr)
    def room1x2(self, rp, rot, rd, door, col, st):
        r = self.r; Re, Rs, Rn, Rw = rot_dir(rot, E), rot_dir(rot, S), rot_dir(rot, N), rot_dir(rot, W)
        if door == E and rd == S: self.add(col.side(r, st), rel(rp, Re, 1), rot)
        elif door == E and rd == N: self.add(col.side(r, st), rel(rel(rp, Re, 1), Rs, 6), rot, "lr")
        elif door == W and rd == N: self.add(col.side(r, st), rel(rel(rp, Re, 7), Rs, 6), rot + 2)
        elif door == W and rd == S: self.add(col.side(r, st), rel(rp, Re, 7), rot, "fb")
        elif door == S and rd == E: self.add(col.side(r, st), rel(rp, Re, 1), rot + 1, "lr")
        elif door == S and rd == W: self.add(col.side(r, st), rel(rp, Re, 7), rot + 1)
        elif door == N and rd == W: self.add(col.side(r, st), rel(rel(rp, Re, 7), Rs, 6), rot + 1, "fb")
        elif door == N and rd == E: self.add(col.side(r, st), rel(rel(rp, Re, 1), Rs, 6), rot + 3)
        elif door == S and rd == N: self.add(col.front(r, st), rel(rel(rp, Re, 1), Rn, 8), rot)
        elif door == N and rd == S: self.add(col.front(r, st), rel(rel(rp, Re, 7), Rs, 14), rot + 2)
        elif door == W and rd == E: self.add(col.front(r, st), rel(rp, Re, 15), rot + 1)
        elif door == E and rd == W: self.add(col.front(r, st), rel(rel(rp, Rw, 7), Rs, 6), rot + 3)
        elif door == UP and rd == E: self.add(col.secret(r), rel(rp, Re, 15), rot + 1)
        elif door == UP and rd == S: self.add(col.secret(r), rel(rel(rp, Re, 1), Rn, 0), rot)
    def room2x2(self, rp, rot, rd, door, col):
        e = s = 0; rt = rot; mi = None
        if door == E and rd == S: e = -7
        elif door == E and rd == N: e, s, mi = -7, 6, "lr"
        elif door == N and rd == E: e, s, rt = 1, 14, rot + 3
        elif door == N and rd == W: e, s, rt, mi = 7, 14, rot + 3, "lr"
        elif door == S and rd == W: e, s, rt = 7, -8, rot + 1
        elif door == S and rd == E: e, s, rt, mi = 1, -8, rot + 1, "lr"
        elif door == W and rd == N: e, s, rt = 15, 6, rot + 2
        elif door == W and rd == S: e, mi = 15, "fb"
        p = rel(rel(rp, rot_dir(rot, E), e), rot_dir(rot, S), s)
        self.add(col.r2x2(self.r), p, rt, mi)

def rot_pos(p, rot):                  # BlockPos.rotate(Rotation)
    x, y, z = p
    if rot == 1: return (-z, y, x)
    if rot == 2: return (-x, y, -z)
    if rot == 3: return (z, y, -x)
    return (x, y, z)
def zero_pos(x, y, z, rot, sx, sz):   # StructureTemplate.getZeroPositionWithTransform(pos, Mirror.NONE, rot, sizeX, sizeZ)
    sx -= 1; sz -= 1
    if rot == 3: return (x, y, z + sx)
    if rot == 1: return (x + sz, y, z)
    if rot == 2: return (x + sx, y, z + sz)
    return (x, y, z)

def place(cv, seed, cx, cz):
    r = JRandom(); r.set_large_feature_seed(seed, cx, cz)
    bx, bz = cx * 16 + 7, cz * 16 + 7
    rot = r.next_int(4)
    ox, oz = {1: (-5, 5), 2: (-5, -5), 3: (5, -5)}.get(rot, (5, 5))
    y = min(cv.top(x, z, "wg") for x, z in ((bx, bz), (bx, bz + oz), (bx + ox, bz), (bx + ox, bz + oz)))
    if y < 60:
        return None
    grid = MansionGrid(r)
    pl = Placer(r); pl.create((bx, y, bz), rot, grid)
    # place every template (decoration random: one per structure, block-level only)
    dr = JRandom(); dr.set_decoration_seed(seed, cx * 16, cz * 16)
    pieces = []; boxes = []
    for (name, pos, prot, mi) in pl.pieces:
        t = J.template("woodland_mansion/" + name)
        boxes.append(T.tpl_box(t, pos, mi, prot, (0, 0, 0)))
    J.clear_trees(cv, boxes, pad=3)
    for (name, pos, prot, mi), box in zip(pl.pieces, boxes):
        t = J.template("woodland_mansion/" + name)
        mk = T.place_template(cv, t, pos, dr, mi, prot, (0, 0, 0), ignore_air=False, waterlog=True)
        for meta, w in mk:
            marker(cv, dr, meta, w, prot)
        pieces.append(T.TPiece("wmp", name, pos, box, {"Rot": tag.String(ROTS[prot]), "Mi": tag.String(T.MIRRORS[mi])}))
    foundation(cv, pieces)
    return T.finish(cv, "mansion", cx, cz, pieces)

def marker(cv, r, meta, w, rot):
    if meta.startswith("Chest"):
        f = {"ChestWest": W, "ChestEast": E, "ChestSouth": S, "ChestNorth": N}.get(meta)
        st = f"chest[facing={rot_dir(rot, f) if f else N},type=single,waterlogged=false]"
        cv.set(*w, st)
        cv.set_be(*w, "chest", {"LootTable": "minecraft:chests/woodland_mansion", "LootTableSeed": tag.Long(r.next_long())})
        return
    mobs = {"Mage": ["evoker"], "Warrior": ["vindicator"], "Group of Allays": ["allay"] * (r.next_int(3) + 1)}.get(meta)
    if not mobs:
        return
    for m in mobs:
        n = {"id": tag.String("minecraft:" + m), "PersistenceRequired": tag.Byte(1),
             "Pos": tag.List[tag.Double]([tag.Double(w[0] + .5), tag.Double(w[1]), tag.Double(w[2] + .5)])}
        if m == "vindicator":      # Vindicator.populateDefaultEquipmentSlots (no raid): iron axe
            n["equipment"] = tag.Compound({"mainhand": tag.Compound({"id": tag.String("minecraft:iron_axe"), "count": tag.Int(1)})})
        cv.W.add_entity(tag.Compound(n), w[0] + .5, w[2] + .5)
    cv.set(*w, "air")

def foundation(cv, pieces):
    """WoodlandMansionStructure.afterPlace: cobblestone under every occupied column of the bottom layer"""
    bb = pieces[0].box.copy()
    for p in pieces[1:]:
        q = p.box; bb = BB(min(bb.x0, q.x0), min(bb.y0, q.y0), min(bb.z0, q.z0), max(bb.x1, q.x1), max(bb.y1, q.y1), max(bb.z1, q.z1))
    y0 = bb.y0
    for x in range(bb.x0, bb.x1 + 1):
        for z in range(bb.z0, bb.z1 + 1):
            if is_air(cv.get(x, y0, z)) or not any(p.box.inside(x, y0, z) for p in pieces):
                continue
            for y in range(y0 - 1, -64, -1):
                b = cv.get(x, y, z)
                if not is_air(b) and not is_liquid(b):
                    break
                cv.set(x, y, z, "cobblestone")
