"""Ocean monument, ported from OceanMonumentStructure / OceanMonumentPieces (Minecraft 26.4, decompiled).
The piece bodies (postProcess) were translated mechanically (scratchpad j2p.py) and fixed by hand; the room graph,
fitters and bounding boxes are hand-ported. Only the top piece (OMB) is saved: on load the game rebuilds the rooms
from its bounding box + orientation + the world seed, exactly as this code does."""
import os, sys
from nbtlib import tag
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Piece, BB, N, E, S, W, HORIZ, is_air, A
from jrand import JRandom

BASE_GRAY = "prismarine"; BASE_LIGHT = "prismarine_bricks"; BASE_BLACK = "dark_prismarine"; DOT_DECO_DATA = BASE_LIGHT
LAMP_BLOCK = "sea_lantern"; FILL_BLOCK = "water[level=0]"
FILL_KEEP = ("ice", "packed_ice", "blue_ice", "water")
SEA = 63
chunkBB = None
class Blocks:
    GOLD_BLOCK = "gold_block"; WET_SPONGE = "wet_sponge"
class _B:
    def defaultBlockState(self): return self.s
def _blk(s):
    b = _B(); b.s = s; return b
Blocks.GOLD_BLOCK = _blk("gold_block"); Blocks.WET_SPONGE = _blk("wet_sponge")

class Rand(JRandom):
    def nextInt(self, n=None): return self.next_int(n)
    def nextBoolean(self): return self.next_bool()

D3 = [(0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0)]      # DOWN UP NORTH SOUTH WEST EAST
OPP3 = [1, 0, 3, 2, 5, 4]
def room_index(x, y, z): return y * 25 + z * 5 + x
SOURCE = room_index(2, 0, 0); TOP_CONNECT = room_index(2, 2, 0); LEFT_CONNECT = room_index(0, 1, 0); RIGHT_CONNECT = room_index(4, 1, 0)

class RoomDef:
    def __init__(self, i):
        self.index = i; self.connections = [None] * 6; self.hasOpening = [False] * 6
        self.claimed = False; self.isSource = False; self.scanIndex = 0
    def setConnection(self, d, o):
        self.connections[d] = o; o.connections[OPP3[d]] = self
    def updateOpenings(self):
        for i in range(6): self.hasOpening[i] = self.connections[i] is not None
    def findSource(self, scan):
        if self.isSource: return True
        self.scanIndex = scan
        for i in range(6):
            c = self.connections[i]
            if c is None or not self.hasOpening[i] or c.scanIndex == scan or not c.findSource(scan): continue
            return True
        return False
    def isSpecial(self): return self.index >= 75
    def countOpenings(self): return sum(self.hasOpening)

def make_bb(x, y, z, d, w, h, dp):
    """StructurePiece.makeBoundingBox"""
    if d in (N, S): return BB(x, y, z, x + w - 1, y + h - 1, z + dp - 1)
    return BB(x, y, z, x + dp - 1, y + h - 1, z + w - 1)

class MPiece(Piece):
    TYPE = "?"
    def __init__(self, orientation, gd, box, room=None):
        super().__init__(gd, box, orientation); self.roomDefinition = room
    @classmethod
    def for_room(cls, orientation, room, rw, rh, rd, gd=1):
        i = room.index; rx, rz, ry = i % 5, i // 5 % 5, i // 25
        b = make_bb(0, 0, 0, orientation, rw * 8, rh * 4, rd * 8)
        if orientation == N: b.move(rx * 8, ry * 4, -(rz + rd) * 8 + 1)
        elif orientation == S: b.move(rx * 8, ry * 4, rz * 8)
        elif orientation == W: b.move(-(rz + rd) * 8 + 1, ry * 4, rx * 8)
        else: b.move(rz * 8, ry * 4, rx * 8)
        p = cls.__new__(cls); MPiece.__init__(p, orientation, gd, b, room); return p
    # StructurePiece API names used by the translated code
    def generateBox(self, lv, x0, y0, z0, x1, y1, z1, edge, fill, skip_air):
        self.box(lv, x0, y0, z0, x1, y1, z1, edge, fill, skip_air)
    def placeBlock(self, lv, st, x, y, z):
        self.place(lv, st, x, y, z)
    def getBlock(self, lv, x, y, z):
        return self.get(lv, x, y, z)
    def getWorldY(self, y): return self.wy(y)
    def fillColumnDown(self, lv, st, x, y, z):
        self.fill_column_down(lv, st, x, y, z)
    def chunkIntersects(self, *a): return True
    def generateWaterBox(self, lv, x0, y0, z0, x1, y1, z1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    b = self.getBlock(lv, x, y, z)
                    if b.split("[")[0] in FILL_KEEP:
                        continue
                    if self.getWorldY(y) >= SEA:
                        self.placeBlock(lv, "air", x, y, z); continue
                    self.placeBlock(lv, FILL_BLOCK, x, y, z)
    def generateDefaultFloor(self, lv, xo, zo, down):
        G, L = BASE_GRAY, BASE_LIGHT
        if down:
            self.generateBox(lv, xo + 0, 0, zo + 0, xo + 2, 0, zo + 7, G, G, False)
            self.generateBox(lv, xo + 5, 0, zo + 0, xo + 7, 0, zo + 7, G, G, False)
            self.generateBox(lv, xo + 3, 0, zo + 0, xo + 4, 0, zo + 2, G, G, False)
            self.generateBox(lv, xo + 3, 0, zo + 5, xo + 4, 0, zo + 7, G, G, False)
            self.generateBox(lv, xo + 3, 0, zo + 2, xo + 4, 0, zo + 2, L, L, False)
            self.generateBox(lv, xo + 3, 0, zo + 5, xo + 4, 0, zo + 5, L, L, False)
            self.generateBox(lv, xo + 2, 0, zo + 3, xo + 2, 0, zo + 4, L, L, False)
            self.generateBox(lv, xo + 5, 0, zo + 3, xo + 5, 0, zo + 4, L, L, False)
        else:
            self.generateBox(lv, xo, 0, zo, xo + 7, 0, zo + 7, G, G, False)
    def generateBoxOnFillOnly(self, lv, x0, y0, z0, x1, y1, z1, st):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    b = self.getBlock(lv, x, y, z)
                    if b not in (FILL_BLOCK, "water"): continue
                    self.placeBlock(lv, st, x, y, z)
    def spawnElder(self, lv, x, y, z):
        px, py, pz = self.wpos(x, y, z)
        n = tag.Compound({"id": tag.String("minecraft:elder_guardian"),
                          "Pos": tag.List[tag.Double]([tag.Double(px + .5), tag.Double(py), tag.Double(pz + .5)]),
                          "Health": tag.Float(80.0), "PersistenceRequired": tag.Byte(1)})
        lv.W.add_entity(n, px + .5, pz + .5)

class OceanMonumentEntryRoom(MPiece):
    TYPE = "OMEntry"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 1, 1)
        return p
    def postProcess(self, lv, random):
        self.generateBox(lv, 0, 3, 0, 2, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 3, 0, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 2, 0, 1, 2, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 2, 0, 7, 2, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 1, 0, 0, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 1, 0, 7, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 1, 7, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 0, 2, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 0, 6, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
        if self.roomDefinition.hasOpening[2]:
            self.generateWaterBox(lv, 3, 1, 7, 4, 2, 7)
        if self.roomDefinition.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 3, 1, 2, 4)
        if self.roomDefinition.hasOpening[5]:
            self.generateWaterBox(lv, 6, 1, 3, 7, 2, 4)

class OceanMonumentCoreRoom(MPiece):
    TYPE = "OMCR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 2, 2, 2)
        return p
    def postProcess(self, lv, random):
        self.generateBoxOnFillOnly(lv, 1, 8, 0, 14, 8, 14, BASE_GRAY)
        y = 7
        block = BASE_LIGHT
        self.generateBox(lv, 0, 7, 0, 0, 7, 15, block, block, False)
        self.generateBox(lv, 15, 7, 0, 15, 7, 15, block, block, False)
        self.generateBox(lv, 1, 7, 0, 15, 7, 0, block, block, False)
        self.generateBox(lv, 1, 7, 15, 14, 7, 15, block, block, False)
        for y in range(1, 6 + 1):
            block = BASE_LIGHT
            if y == 2  or  y == 6:
                block = BASE_GRAY
            for x in range(0, 15 + 1, 15):
                self.generateBox(lv, x, y, 0, x, y, 1, block, block, False)
                self.generateBox(lv, x, y, 6, x, y, 9, block, block, False)
                self.generateBox(lv, x, y, 14, x, y, 15, block, block, False)
            self.generateBox(lv, 1, y, 0, 1, y, 0, block, block, False)
            self.generateBox(lv, 6, y, 0, 9, y, 0, block, block, False)
            self.generateBox(lv, 14, y, 0, 14, y, 0, block, block, False)
            self.generateBox(lv, 1, y, 15, 14, y, 15, block, block, False)
        self.generateBox(lv, 6, 3, 6, 9, 6, 9, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 7, 4, 7, 8, 5, 8, Blocks.GOLD_BLOCK.defaultBlockState(), Blocks.GOLD_BLOCK.defaultBlockState(), False)
        for y in range(3, 6 + 1, 3):
            for x in range(6, 9 + 1, 3):
                self.placeBlock(lv, LAMP_BLOCK, x, y, 6)
                self.placeBlock(lv, LAMP_BLOCK, x, y, 9)
        self.generateBox(lv, 5, 1, 6, 5, 2, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 9, 5, 2, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 1, 6, 10, 2, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 1, 9, 10, 2, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 1, 5, 6, 2, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 1, 5, 9, 2, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 1, 10, 6, 2, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 1, 10, 9, 2, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 2, 5, 5, 6, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 2, 10, 5, 6, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 2, 5, 10, 6, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 2, 10, 10, 6, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 7, 1, 5, 7, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 7, 1, 10, 7, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 7, 9, 5, 7, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 7, 9, 10, 7, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 7, 5, 6, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 7, 10, 6, 7, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 7, 5, 14, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 7, 10, 14, 7, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 1, 2, 2, 1, 3, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 1, 2, 3, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 13, 1, 2, 13, 1, 3, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 12, 1, 2, 12, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 1, 12, 2, 1, 13, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 1, 13, 3, 1, 13, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 13, 1, 12, 13, 1, 13, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 12, 1, 13, 12, 1, 13, BASE_LIGHT, BASE_LIGHT, False)

class OceanMonumentSimpleRoom(MPiece):
    TYPE = "OMSimple"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 1, 1)
        p.mainDesign = random.nextInt(3)
        return p
    def postProcess(self, lv, random):
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 0, 0, self.roomDefinition.hasOpening[0])
        if self.roomDefinition.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 4, 1, 6, 4, 6, BASE_GRAY)
        centerPillar = self.mainDesign != 0  and  random.nextBoolean()  and   not self.roomDefinition.hasOpening[0]  and   not self.roomDefinition.hasOpening[1]  and  self.roomDefinition.countOpenings() > 1
        bl = centerPillar
        if self.mainDesign == 0:
            self.generateBox(lv, 0, 1, 0, 2, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 3, 0, 2, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 2, 0, 0, 2, 2, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 1, 2, 0, 2, 2, 0, BASE_GRAY, BASE_GRAY, False)
            self.placeBlock(lv, LAMP_BLOCK, 1, 2, 1)
            self.generateBox(lv, 5, 1, 0, 7, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 5, 3, 0, 7, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 2, 0, 7, 2, 2, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 5, 2, 0, 6, 2, 0, BASE_GRAY, BASE_GRAY, False)
            self.placeBlock(lv, LAMP_BLOCK, 6, 2, 1)
            self.generateBox(lv, 0, 1, 5, 2, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 3, 5, 2, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 2, 5, 0, 2, 7, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 1, 2, 7, 2, 2, 7, BASE_GRAY, BASE_GRAY, False)
            self.placeBlock(lv, LAMP_BLOCK, 1, 2, 6)
            self.generateBox(lv, 5, 1, 5, 7, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 5, 3, 5, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 2, 5, 7, 2, 7, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 5, 2, 7, 6, 2, 7, BASE_GRAY, BASE_GRAY, False)
            self.placeBlock(lv, LAMP_BLOCK, 6, 2, 6)
            if self.roomDefinition.hasOpening[3]:
                self.generateBox(lv, 3, 3, 0, 4, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 3, 3, 0, 4, 3, 1, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 3, 2, 0, 4, 2, 0, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 3, 1, 0, 4, 1, 1, BASE_LIGHT, BASE_LIGHT, False)
            if self.roomDefinition.hasOpening[2]:
                self.generateBox(lv, 3, 3, 7, 4, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 3, 3, 6, 4, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 3, 2, 7, 4, 2, 7, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 3, 1, 6, 4, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            if self.roomDefinition.hasOpening[4]:
                self.generateBox(lv, 0, 3, 3, 0, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 0, 3, 3, 1, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 0, 2, 3, 0, 2, 4, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 0, 1, 3, 1, 1, 4, BASE_LIGHT, BASE_LIGHT, False)
            if self.roomDefinition.hasOpening[5]:
                self.generateBox(lv, 7, 3, 3, 7, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 6, 3, 3, 7, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 7, 2, 3, 7, 2, 4, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 6, 1, 3, 7, 1, 4, BASE_LIGHT, BASE_LIGHT, False)
        elif self.mainDesign == 1:
            self.generateBox(lv, 2, 1, 2, 2, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 2, 1, 5, 2, 3, 5, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 5, 1, 5, 5, 3, 5, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 5, 1, 2, 5, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.placeBlock(lv, LAMP_BLOCK, 2, 2, 2)
            self.placeBlock(lv, LAMP_BLOCK, 2, 2, 5)
            self.placeBlock(lv, LAMP_BLOCK, 5, 2, 5)
            self.placeBlock(lv, LAMP_BLOCK, 5, 2, 2)
            self.generateBox(lv, 0, 1, 0, 1, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 1, 1, 0, 3, 1, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 1, 7, 1, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 1, 6, 0, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 7, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 1, 6, 7, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 0, 7, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 1, 1, 7, 3, 1, BASE_LIGHT, BASE_LIGHT, False)
            self.placeBlock(lv, BASE_GRAY, 1, 2, 0)
            self.placeBlock(lv, BASE_GRAY, 0, 2, 1)
            self.placeBlock(lv, BASE_GRAY, 1, 2, 7)
            self.placeBlock(lv, BASE_GRAY, 0, 2, 6)
            self.placeBlock(lv, BASE_GRAY, 6, 2, 7)
            self.placeBlock(lv, BASE_GRAY, 7, 2, 6)
            self.placeBlock(lv, BASE_GRAY, 6, 2, 0)
            self.placeBlock(lv, BASE_GRAY, 7, 2, 1)
            if  not self.roomDefinition.hasOpening[3]:
                self.generateBox(lv, 1, 3, 0, 6, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 1, 2, 0, 6, 2, 0, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 1, 1, 0, 6, 1, 0, BASE_LIGHT, BASE_LIGHT, False)
            if  not self.roomDefinition.hasOpening[2]:
                self.generateBox(lv, 1, 3, 7, 6, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 1, 2, 7, 6, 2, 7, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 1, 1, 7, 6, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            if  not self.roomDefinition.hasOpening[4]:
                self.generateBox(lv, 0, 3, 1, 0, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 0, 2, 1, 0, 2, 6, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 0, 1, 1, 0, 1, 6, BASE_LIGHT, BASE_LIGHT, False)
            if  not self.roomDefinition.hasOpening[5]:
                self.generateBox(lv, 7, 3, 1, 7, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 7, 2, 1, 7, 2, 6, BASE_GRAY, BASE_GRAY, False)
                self.generateBox(lv, 7, 1, 1, 7, 1, 6, BASE_LIGHT, BASE_LIGHT, False)
        elif self.mainDesign == 2:
            self.generateBox(lv, 0, 1, 0, 0, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 1, 0, 7, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 0, 6, 1, 0, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 7, 6, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 2, 0, 0, 2, 7, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 7, 2, 0, 7, 2, 7, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 1, 2, 0, 6, 2, 0, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 1, 2, 7, 6, 2, 7, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 0, 3, 0, 0, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 3, 0, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 3, 0, 6, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 3, 7, 6, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 0, 1, 3, 0, 2, 4, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 7, 1, 3, 7, 2, 4, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 3, 1, 0, 4, 2, 0, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 3, 1, 7, 4, 2, 7, BASE_BLACK, BASE_BLACK, False)
            if self.roomDefinition.hasOpening[3]:
                self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)
            if self.roomDefinition.hasOpening[2]:
                self.generateWaterBox(lv, 3, 1, 7, 4, 2, 7)
            if self.roomDefinition.hasOpening[4]:
                self.generateWaterBox(lv, 0, 1, 3, 0, 2, 4)
            if self.roomDefinition.hasOpening[5]:
                self.generateWaterBox(lv, 7, 1, 3, 7, 2, 4)
        if centerPillar:
            self.generateBox(lv, 3, 1, 3, 4, 1, 4, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 3, 2, 3, 4, 2, 4, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 3, 3, 3, 4, 3, 4, BASE_LIGHT, BASE_LIGHT, False)

class OceanMonumentSimpleTopRoom(MPiece):
    TYPE = "OMSimpleT"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 1, 1)
        return p
    def postProcess(self, lv, random):
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 0, 0, self.roomDefinition.hasOpening[0])
        if self.roomDefinition.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 4, 1, 6, 4, 6, BASE_GRAY)
        for x in range(1, 6 + 1):
            for z in range(1, 6 + 1):
                if random.nextInt(3) == 0:
                    continue
                y0 = 2 + (0 if random.nextInt(4) == 0 else 1)
                wetSponge = Blocks.WET_SPONGE.defaultBlockState()
                self.generateBox(lv, x, y0, z, x, 3, z, wetSponge, wetSponge, False)
        self.generateBox(lv, 0, 1, 0, 0, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 1, 0, 7, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 0, 6, 1, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 7, 6, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 2, 0, 0, 2, 7, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 7, 2, 0, 7, 2, 7, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 1, 2, 0, 6, 2, 0, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 1, 2, 7, 6, 2, 7, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 0, 3, 0, 0, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 3, 0, 7, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 0, 6, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 7, 6, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 1, 3, 0, 2, 4, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 7, 1, 3, 7, 2, 4, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 3, 1, 0, 4, 2, 0, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 3, 1, 7, 4, 2, 7, BASE_BLACK, BASE_BLACK, False)
        if self.roomDefinition.hasOpening[3]:
            self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)

class OceanMonumentDoubleYRoom(MPiece):
    TYPE = "OMDYR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 2, 1)
        return p
    def postProcess(self, lv, random):
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 0, 0, self.roomDefinition.hasOpening[0])
        above = self.roomDefinition.connections[1]
        if above.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 8, 1, 6, 8, 6, BASE_GRAY)
        self.generateBox(lv, 0, 4, 0, 0, 4, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 4, 0, 7, 4, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 4, 0, 6, 4, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 4, 7, 6, 4, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 4, 1, 2, 4, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 4, 2, 1, 4, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 4, 1, 5, 4, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 4, 2, 6, 4, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 4, 5, 2, 4, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 4, 5, 1, 4, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 4, 5, 5, 4, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 4, 5, 6, 4, 5, BASE_LIGHT, BASE_LIGHT, False)
        definition = self.roomDefinition
        for y in range(1, 5 + 1, 4):
            z = 0
            if definition.hasOpening[3]:
                self.generateBox(lv, 2, y, z, 2, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 5, y, z, 5, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 3, y + 2, z, 4, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 0, y, z, 7, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 0, y + 1, z, 7, y + 1, z, BASE_GRAY, BASE_GRAY, False)
            z = 7
            if definition.hasOpening[2]:
                self.generateBox(lv, 2, y, z, 2, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 5, y, z, 5, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 3, y + 2, z, 4, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, 0, y, z, 7, y + 2, z, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 0, y + 1, z, 7, y + 1, z, BASE_GRAY, BASE_GRAY, False)
            x = 0
            if definition.hasOpening[4]:
                self.generateBox(lv, x, y, 2, x, y + 2, 2, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y, 5, x, y + 2, 5, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y + 2, 3, x, y + 2, 4, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, x, y, 0, x, y + 2, 7, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y + 1, 0, x, y + 1, 7, BASE_GRAY, BASE_GRAY, False)
            x = 7
            if definition.hasOpening[5]:
                self.generateBox(lv, x, y, 2, x, y + 2, 2, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y, 5, x, y + 2, 5, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y + 2, 3, x, y + 2, 4, BASE_LIGHT, BASE_LIGHT, False)
            else:
                self.generateBox(lv, x, y, 0, x, y + 2, 7, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, y + 1, 0, x, y + 1, 7, BASE_GRAY, BASE_GRAY, False)
            definition = above

class OceanMonumentDoubleXRoom(MPiece):
    TYPE = "OMDXR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 2, 1, 1)
        return p
    def postProcess(self, lv, random):
        east = self.roomDefinition.connections[5]
        west = self.roomDefinition
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 8, 0, east.hasOpening[0])
            self.generateDefaultFloor(lv, 0, 0, west.hasOpening[0])
        if west.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 4, 1, 7, 4, 6, BASE_GRAY)
        if east.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 8, 4, 1, 14, 4, 6, BASE_GRAY)
        self.generateBox(lv, 0, 3, 0, 0, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 15, 3, 0, 15, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 0, 15, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 7, 14, 3, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 2, 0, 0, 2, 7, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 15, 2, 0, 15, 2, 7, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 1, 2, 0, 15, 2, 0, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 1, 2, 7, 14, 2, 7, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 0, 1, 0, 0, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 15, 1, 0, 15, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 0, 15, 1, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 7, 14, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 0, 10, 1, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 2, 0, 9, 2, 3, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 5, 3, 0, 10, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.placeBlock(lv, LAMP_BLOCK, 6, 2, 3)
        self.placeBlock(lv, LAMP_BLOCK, 9, 2, 3)
        if west.hasOpening[3]:
            self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)
        if west.hasOpening[2]:
            self.generateWaterBox(lv, 3, 1, 7, 4, 2, 7)
        if west.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 3, 0, 2, 4)
        if east.hasOpening[3]:
            self.generateWaterBox(lv, 11, 1, 0, 12, 2, 0)
        if east.hasOpening[2]:
            self.generateWaterBox(lv, 11, 1, 7, 12, 2, 7)
        if east.hasOpening[5]:
            self.generateWaterBox(lv, 15, 1, 3, 15, 2, 4)

class OceanMonumentDoubleZRoom(MPiece):
    TYPE = "OMDZR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 1, 2)
        return p
    def postProcess(self, lv, random):
        north = self.roomDefinition.connections[2]
        south = self.roomDefinition
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 0, 8, north.hasOpening[0])
            self.generateDefaultFloor(lv, 0, 0, south.hasOpening[0])
        if south.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 4, 1, 6, 4, 7, BASE_GRAY)
        if north.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 4, 8, 6, 4, 14, BASE_GRAY)
        self.generateBox(lv, 0, 3, 0, 0, 3, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 3, 0, 7, 3, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 0, 7, 3, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 15, 6, 3, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, 2, 0, 0, 2, 15, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 7, 2, 0, 7, 2, 15, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 1, 2, 0, 7, 2, 0, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 1, 2, 15, 6, 2, 15, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 0, 1, 0, 0, 1, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 7, 1, 0, 7, 1, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 0, 7, 1, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 15, 6, 1, 15, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 1, 1, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 1, 1, 6, 1, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 1, 1, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 3, 1, 6, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 1, 13, 1, 1, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 1, 13, 6, 1, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 3, 13, 1, 3, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, 3, 13, 6, 3, 14, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 1, 6, 2, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 6, 5, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 1, 9, 2, 3, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 9, 5, 3, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 2, 6, 4, 2, 6, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 2, 9, 4, 2, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 2, 2, 7, 2, 2, 8, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 2, 7, 5, 2, 8, BASE_LIGHT, BASE_LIGHT, False)
        self.placeBlock(lv, LAMP_BLOCK, 2, 2, 5)
        self.placeBlock(lv, LAMP_BLOCK, 5, 2, 5)
        self.placeBlock(lv, LAMP_BLOCK, 2, 2, 10)
        self.placeBlock(lv, LAMP_BLOCK, 5, 2, 10)
        self.placeBlock(lv, BASE_LIGHT, 2, 3, 5)
        self.placeBlock(lv, BASE_LIGHT, 5, 3, 5)
        self.placeBlock(lv, BASE_LIGHT, 2, 3, 10)
        self.placeBlock(lv, BASE_LIGHT, 5, 3, 10)
        if south.hasOpening[3]:
            self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)
        if south.hasOpening[5]:
            self.generateWaterBox(lv, 7, 1, 3, 7, 2, 4)
        if south.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 3, 0, 2, 4)
        if north.hasOpening[2]:
            self.generateWaterBox(lv, 3, 1, 15, 4, 2, 15)
        if north.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 11, 0, 2, 12)
        if north.hasOpening[5]:
            self.generateWaterBox(lv, 7, 1, 11, 7, 2, 12)

class OceanMonumentDoubleXYRoom(MPiece):
    TYPE = "OMDXYR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 2, 2, 1)
        return p
    def postProcess(self, lv, random):
        east = self.roomDefinition.connections[5]
        west = self.roomDefinition
        westUp = west.connections[1]
        eastUp = east.connections[1]
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 8, 0, east.hasOpening[0])
            self.generateDefaultFloor(lv, 0, 0, west.hasOpening[0])
        if westUp.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 8, 1, 7, 8, 6, BASE_GRAY)
        if eastUp.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 8, 8, 1, 14, 8, 6, BASE_GRAY)
        for y in range(1, 7 + 1):
            block = BASE_LIGHT
            if y == 2  or  y == 6:
                block = BASE_GRAY
            self.generateBox(lv, 0, y, 0, 0, y, 7, block, block, False)
            self.generateBox(lv, 15, y, 0, 15, y, 7, block, block, False)
            self.generateBox(lv, 1, y, 0, 15, y, 0, block, block, False)
            self.generateBox(lv, 1, y, 7, 14, y, 7, block, block, False)
        self.generateBox(lv, 2, 1, 3, 2, 7, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 1, 2, 4, 7, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 3, 1, 5, 4, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 13, 1, 3, 13, 7, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 11, 1, 2, 12, 7, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 11, 1, 5, 12, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 1, 3, 5, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 1, 3, 10, 3, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 7, 2, 10, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 5, 2, 5, 7, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 5, 2, 10, 7, 2, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 5, 5, 5, 5, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 10, 5, 5, 10, 7, 5, BASE_LIGHT, BASE_LIGHT, False)
        self.placeBlock(lv, BASE_LIGHT, 6, 6, 2)
        self.placeBlock(lv, BASE_LIGHT, 9, 6, 2)
        self.placeBlock(lv, BASE_LIGHT, 6, 6, 5)
        self.placeBlock(lv, BASE_LIGHT, 9, 6, 5)
        self.generateBox(lv, 5, 4, 3, 6, 4, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 4, 3, 10, 4, 4, BASE_LIGHT, BASE_LIGHT, False)
        self.placeBlock(lv, LAMP_BLOCK, 5, 4, 2)
        self.placeBlock(lv, LAMP_BLOCK, 5, 4, 5)
        self.placeBlock(lv, LAMP_BLOCK, 10, 4, 2)
        self.placeBlock(lv, LAMP_BLOCK, 10, 4, 5)
        if west.hasOpening[3]:
            self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)
        if west.hasOpening[2]:
            self.generateWaterBox(lv, 3, 1, 7, 4, 2, 7)
        if west.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 3, 0, 2, 4)
        if east.hasOpening[3]:
            self.generateWaterBox(lv, 11, 1, 0, 12, 2, 0)
        if east.hasOpening[2]:
            self.generateWaterBox(lv, 11, 1, 7, 12, 2, 7)
        if east.hasOpening[5]:
            self.generateWaterBox(lv, 15, 1, 3, 15, 2, 4)
        if westUp.hasOpening[3]:
            self.generateWaterBox(lv, 3, 5, 0, 4, 6, 0)
        if westUp.hasOpening[2]:
            self.generateWaterBox(lv, 3, 5, 7, 4, 6, 7)
        if westUp.hasOpening[4]:
            self.generateWaterBox(lv, 0, 5, 3, 0, 6, 4)
        if eastUp.hasOpening[3]:
            self.generateWaterBox(lv, 11, 5, 0, 12, 6, 0)
        if eastUp.hasOpening[2]:
            self.generateWaterBox(lv, 11, 5, 7, 12, 6, 7)
        if eastUp.hasOpening[5]:
            self.generateWaterBox(lv, 15, 5, 3, 15, 6, 4)

class OceanMonumentDoubleYZRoom(MPiece):
    TYPE = "OMDYZR"
    @classmethod
    def make(cls, orientation, room, random=None):
        p = cls.for_room(orientation, room, 1, 2, 2)
        return p
    def postProcess(self, lv, random):
        north = self.roomDefinition.connections[2]
        south = self.roomDefinition
        northUp = north.connections[1]
        southUp = south.connections[1]
        if self.roomDefinition.index // 25 > 0:
            self.generateDefaultFloor(lv, 0, 8, north.hasOpening[0])
            self.generateDefaultFloor(lv, 0, 0, south.hasOpening[0])
        if southUp.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 8, 1, 6, 8, 7, BASE_GRAY)
        if northUp.connections[1] == None:
            self.generateBoxOnFillOnly(lv, 1, 8, 8, 6, 8, 14, BASE_GRAY)
        for y in range(1, 7 + 1):
            block = BASE_LIGHT
            if y == 2  or  y == 6:
                block = BASE_GRAY
            self.generateBox(lv, 0, y, 0, 0, y, 15, block, block, False)
            self.generateBox(lv, 7, y, 0, 7, y, 15, block, block, False)
            self.generateBox(lv, 1, y, 0, 6, y, 0, block, block, False)
            self.generateBox(lv, 1, y, 15, 6, y, 15, block, block, False)
        for y in range(1, 7 + 1):
            block = BASE_BLACK
            if y == 2  or  y == 6:
                block = LAMP_BLOCK
            self.generateBox(lv, 3, y, 7, 4, y, 8, block, block, False)
        if south.hasOpening[3]:
            self.generateWaterBox(lv, 3, 1, 0, 4, 2, 0)
        if south.hasOpening[5]:
            self.generateWaterBox(lv, 7, 1, 3, 7, 2, 4)
        if south.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 3, 0, 2, 4)
        if north.hasOpening[2]:
            self.generateWaterBox(lv, 3, 1, 15, 4, 2, 15)
        if north.hasOpening[4]:
            self.generateWaterBox(lv, 0, 1, 11, 0, 2, 12)
        if north.hasOpening[5]:
            self.generateWaterBox(lv, 7, 1, 11, 7, 2, 12)
        if southUp.hasOpening[3]:
            self.generateWaterBox(lv, 3, 5, 0, 4, 6, 0)
        if southUp.hasOpening[5]:
            self.generateWaterBox(lv, 7, 5, 3, 7, 6, 4)
            self.generateBox(lv, 5, 4, 2, 6, 4, 5, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 2, 6, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 5, 6, 3, 5, BASE_LIGHT, BASE_LIGHT, False)
        if southUp.hasOpening[4]:
            self.generateWaterBox(lv, 0, 5, 3, 0, 6, 4)
            self.generateBox(lv, 1, 4, 2, 2, 4, 5, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 2, 1, 3, 2, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 5, 1, 3, 5, BASE_LIGHT, BASE_LIGHT, False)
        if northUp.hasOpening[2]:
            self.generateWaterBox(lv, 3, 5, 15, 4, 6, 15)
        if northUp.hasOpening[4]:
            self.generateWaterBox(lv, 0, 5, 11, 0, 6, 12)
            self.generateBox(lv, 1, 4, 10, 2, 4, 13, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 10, 1, 3, 10, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 1, 1, 13, 1, 3, 13, BASE_LIGHT, BASE_LIGHT, False)
        if northUp.hasOpening[5]:
            self.generateWaterBox(lv, 7, 5, 11, 7, 6, 12)
            self.generateBox(lv, 5, 4, 10, 6, 4, 13, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 10, 6, 3, 10, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 1, 13, 6, 3, 13, BASE_LIGHT, BASE_LIGHT, False)

class OceanMonumentWingRoom(MPiece):
    TYPE = "OMWR"
    def __init__(self, orientation, box, rv):
        super().__init__(orientation, 1, box); self.mainDesign = rv & 1
    def postProcess(self, lv, random):
        if self.mainDesign == 0:
            for i in range(0, 4):
                self.generateBox(lv, 10 - i, 3 - i, 20 - i, 12 + i, 3 - i, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 0, 6, 15, 0, 16, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 6, 0, 6, 6, 3, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 16, 0, 6, 16, 3, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 1, 7, 7, 1, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 15, 1, 7, 15, 1, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 7, 1, 6, 9, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 13, 1, 6, 15, 3, 6, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 8, 1, 7, 9, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 13, 1, 7, 14, 1, 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 9, 0, 5, 13, 0, 5, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 10, 0, 7, 12, 0, 7, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 8, 0, 10, 8, 0, 12, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 14, 0, 10, 14, 0, 12, BASE_BLACK, BASE_BLACK, False)
            for z in range(18, 7 - 1, -3):
                self.placeBlock(lv, LAMP_BLOCK, 6, 3, z)
                self.placeBlock(lv, LAMP_BLOCK, 16, 3, z)
            self.placeBlock(lv, LAMP_BLOCK, 10, 0, 10)
            self.placeBlock(lv, LAMP_BLOCK, 12, 0, 10)
            self.placeBlock(lv, LAMP_BLOCK, 10, 0, 12)
            self.placeBlock(lv, LAMP_BLOCK, 12, 0, 12)
            self.placeBlock(lv, LAMP_BLOCK, 8, 3, 6)
            self.placeBlock(lv, LAMP_BLOCK, 14, 3, 6)
            self.placeBlock(lv, BASE_LIGHT, 4, 2, 4)
            self.placeBlock(lv, LAMP_BLOCK, 4, 1, 4)
            self.placeBlock(lv, BASE_LIGHT, 4, 0, 4)
            self.placeBlock(lv, BASE_LIGHT, 18, 2, 4)
            self.placeBlock(lv, LAMP_BLOCK, 18, 1, 4)
            self.placeBlock(lv, BASE_LIGHT, 18, 0, 4)
            self.placeBlock(lv, BASE_LIGHT, 4, 2, 18)
            self.placeBlock(lv, LAMP_BLOCK, 4, 1, 18)
            self.placeBlock(lv, BASE_LIGHT, 4, 0, 18)
            self.placeBlock(lv, BASE_LIGHT, 18, 2, 18)
            self.placeBlock(lv, LAMP_BLOCK, 18, 1, 18)
            self.placeBlock(lv, BASE_LIGHT, 18, 0, 18)
            self.placeBlock(lv, BASE_LIGHT, 9, 7, 20)
            self.placeBlock(lv, BASE_LIGHT, 13, 7, 20)
            self.generateBox(lv, 6, 0, 21, 7, 4, 21, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 15, 0, 21, 16, 4, 21, BASE_LIGHT, BASE_LIGHT, False)
            self.spawnElder(lv, 11, 2, 16)
        elif self.mainDesign == 1:
            self.generateBox(lv, 9, 3, 18, 13, 3, 20, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 9, 0, 18, 9, 2, 18, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 13, 0, 18, 13, 2, 18, BASE_LIGHT, BASE_LIGHT, False)
            x = 9
            z = 20
            y = 5
            for i in range(0, 2):
                self.placeBlock(lv, BASE_LIGHT, x, 6, 20)
                self.placeBlock(lv, LAMP_BLOCK, x, 5, 20)
                self.placeBlock(lv, BASE_LIGHT, x, 4, 20)
                x = 13
            self.generateBox(lv, 7, 3, 7, 15, 3, 14, BASE_LIGHT, BASE_LIGHT, False)
            x = 10
            for i in range(0, 2):
                self.generateBox(lv, x, 0, 10, x, 6, 10, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, 0, 12, x, 6, 12, BASE_LIGHT, BASE_LIGHT, False)
                self.placeBlock(lv, LAMP_BLOCK, x, 0, 10)
                self.placeBlock(lv, LAMP_BLOCK, x, 0, 12)
                self.placeBlock(lv, LAMP_BLOCK, x, 4, 10)
                self.placeBlock(lv, LAMP_BLOCK, x, 4, 12)
                x = 12
            x = 8
            for i in range(0, 2):
                self.generateBox(lv, x, 0, 7, x, 2, 7, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, x, 0, 14, x, 2, 14, BASE_LIGHT, BASE_LIGHT, False)
                x = 14
            self.generateBox(lv, 8, 3, 8, 8, 3, 13, BASE_BLACK, BASE_BLACK, False)
            self.generateBox(lv, 14, 3, 8, 14, 3, 13, BASE_BLACK, BASE_BLACK, False)
            self.spawnElder(lv, 11, 5, 13)

class OceanMonumentPenthouse(MPiece):
    TYPE = "OMPenthouse"
    def __init__(self, orientation, box):
        super().__init__(orientation, 1, box)
    def postProcess(self, lv, random):
        self.generateBox(lv, 2, -1, 2, 11, -1, 11, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 0, -1, 0, 1, -1, 11, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 12, -1, 0, 13, -1, 11, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 2, -1, 0, 11, -1, 1, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 2, -1, 12, 11, -1, 13, BASE_GRAY, BASE_GRAY, False)
        self.generateBox(lv, 0, 0, 0, 0, 0, 13, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 13, 0, 0, 13, 0, 13, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 0, 0, 12, 0, 0, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 1, 0, 13, 12, 0, 13, BASE_LIGHT, BASE_LIGHT, False)
        for i in range(2, 11 + 1, 3):
            self.placeBlock(lv, LAMP_BLOCK, 0, 0, i)
            self.placeBlock(lv, LAMP_BLOCK, 13, 0, i)
            self.placeBlock(lv, LAMP_BLOCK, i, 0, 0)
        self.generateBox(lv, 2, 0, 3, 4, 0, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 9, 0, 3, 11, 0, 9, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 4, 0, 9, 9, 0, 11, BASE_LIGHT, BASE_LIGHT, False)
        self.placeBlock(lv, BASE_LIGHT, 5, 0, 8)
        self.placeBlock(lv, BASE_LIGHT, 8, 0, 8)
        self.placeBlock(lv, BASE_LIGHT, 10, 0, 10)
        self.placeBlock(lv, BASE_LIGHT, 3, 0, 10)
        self.generateBox(lv, 3, 0, 3, 3, 0, 7, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 10, 0, 3, 10, 0, 7, BASE_BLACK, BASE_BLACK, False)
        self.generateBox(lv, 6, 0, 10, 7, 0, 10, BASE_BLACK, BASE_BLACK, False)
        x = 3
        for i in range(0, 2):
            for z in range(2, 8 + 1, 3):
                self.generateBox(lv, x, 0, z, x, 2, z, BASE_LIGHT, BASE_LIGHT, False)
            x = 10
        self.generateBox(lv, 5, 0, 10, 5, 2, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 8, 0, 10, 8, 2, 10, BASE_LIGHT, BASE_LIGHT, False)
        self.generateBox(lv, 6, -1, 7, 7, -1, 8, BASE_BLACK, BASE_BLACK, False)
        self.generateWaterBox(lv, 6, -1, 3, 7, -1, 4)
        self.spawnElder(lv, 6, 1, 6)

def _fit_room(d, R):
    """the 7 MonumentRoomFitters in order; returns a piece or None"""
    H, C = d.hasOpening, d.connections
    if H[5] and not C[5].claimed and H[1] and not C[1].claimed and C[5].hasOpening[1] and not C[5].connections[1].claimed:
        d.claimed = C[5].claimed = C[1].claimed = C[5].connections[1].claimed = True
        return OceanMonumentDoubleXYRoom, d
    if H[2] and not C[2].claimed and H[1] and not C[1].claimed and C[2].hasOpening[1] and not C[2].connections[1].claimed:
        d.claimed = C[2].claimed = C[1].claimed = C[2].connections[1].claimed = True
        return OceanMonumentDoubleYZRoom, d
    if H[2] and not C[2].claimed:
        src = d
        src.claimed = True; src.connections[2].claimed = True
        return OceanMonumentDoubleZRoom, src
    if H[5] and not C[5].claimed:
        d.claimed = C[5].claimed = True
        return OceanMonumentDoubleXRoom, d
    if H[1] and not C[1].claimed:
        d.claimed = C[1].claimed = True
        return OceanMonumentDoubleYRoom, d
    if not H[4] and not H[5] and not H[2] and not H[3] and not H[1]:
        d.claimed = True
        return OceanMonumentSimpleTopRoom, d
    d.claimed = True
    return OceanMonumentSimpleRoom, d

class MonumentBuilding(MPiece):
    TYPE = "OMB"
    def __init__(self, random, west, north, direction):
        super().__init__(direction, 0, make_bb(west, 39, north, direction, 58, 23, 58))
        self.childPieces = []
        defs = self.generateRoomGraph(random)
        self.sourceRoom.claimed = True
        self.childPieces.append(OceanMonumentEntryRoom.make(direction, self.sourceRoom))
        self.childPieces.append(OceanMonumentCoreRoom.make(direction, self.coreRoom))
        for d in defs:
            if d.claimed or d.isSpecial():
                continue
            cls, src = _fit_room(d, random)
            self.childPieces.append(cls.make(direction, src, random))
        off = self.wpos(9, 0, 22)
        for c in self.childPieces:
            c.bb.move(*off)
        def corners(a, b):
            p, q = self.wpos(*a), self.wpos(*b)
            return BB(min(p[0], q[0]), min(p[1], q[1]), min(p[2], q[2]), max(p[0], q[0]), max(p[1], q[1]), max(p[2], q[2]))
        left = corners((1, 1, 1), (23, 8, 21)); right = corners((34, 1, 1), (56, 8, 21)); pent = corners((22, 13, 22), (35, 17, 35))
        wr = random.nextInt()
        self.childPieces.append(OceanMonumentWingRoom(direction, left, wr)); wr += 1
        self.childPieces.append(OceanMonumentWingRoom(direction, right, wr)); wr += 1
        self.childPieces.append(OceanMonumentPenthouse(direction, pent))
    def generateRoomGraph(self, random):
        g = [None] * 75
        for x in range(5):
            for z in range(4):
                p = room_index(x, 0, z); g[p] = RoomDef(p)
        for x in range(5):
            for z in range(4):
                p = room_index(x, 1, z); g[p] = RoomDef(p)
        for x in range(1, 4):
            for z in range(2):
                p = room_index(x, 2, z); g[p] = RoomDef(p)
        self.sourceRoom = g[SOURCE]
        for x in range(5):
            for z in range(5):
                for y in range(3):
                    p = room_index(x, y, z)
                    if g[p] is None:
                        continue
                    for d in range(6):
                        nx, ny, nz = x + D3[d][0], y + D3[d][1], z + D3[d][2]
                        if nx < 0 or nx >= 5 or nz < 0 or nz >= 5 or ny < 0 or ny >= 3:
                            continue
                        q = room_index(nx, ny, nz)
                        if g[q] is None:
                            continue
                        if nz == z:
                            g[p].setConnection(d, g[q])
                        else:
                            g[p].setConnection(OPP3[d], g[q])
        roof, lw, rw = RoomDef(1003), RoomDef(1001), RoomDef(1002)
        g[TOP_CONNECT].setConnection(1, roof); g[LEFT_CONNECT].setConnection(3, lw); g[RIGHT_CONNECT].setConnection(3, rw)
        roof.claimed = lw.claimed = rw.claimed = True
        self.sourceRoom.isSource = True
        c = self.coreRoom = g[room_index(random.nextInt(4), 0, 2)]
        c.claimed = True
        c.connections[5].claimed = True; c.connections[2].claimed = True; c.connections[5].connections[2].claimed = True
        c.connections[1].claimed = True; c.connections[5].connections[1].claimed = True; c.connections[2].connections[1].claimed = True
        c.connections[5].connections[2].connections[1].claimed = True
        defs = []
        for d in g:
            if d is None:
                continue
            d.updateOpenings(); defs.append(d)
        roof.updateOpenings()
        for i in range(len(defs), 1, -1):                 # Util.shuffle
            j = random.nextInt(i); defs[i - 1], defs[j] = defs[j], defs[i - 1]
        scan = 1
        for d in defs:
            close = 0; att = 0
            while close < 2 and att < 5:
                att += 1
                f = random.nextInt(6)
                if not d.hasOpening[f]:
                    continue
                of = OPP3[f]
                d.hasOpening[f] = False; d.connections[f].hasOpening[of] = False
                a = d.findSource(scan); scan += 1
                ok = a and d.connections[f].findSource(scan)
                if a: scan += 1
                if ok:
                    close += 1; continue
                d.hasOpening[f] = True; d.connections[f].hasOpening[of] = True
        defs += [roof, lw, rw]
        return defs
    def postProcess(self, lv, random):
        waterHeight = max(SEA, 64) - self.bb.y0
        self.generateWaterBox(lv, 0, 0, 0, 58, waterHeight, 58)
        self.generateWing(False, 0, lv, random)
        self.generateWing(True, 33, lv, random)
        self.generateEntranceArchs(lv, random)
        self.generateEntranceWall(lv, random)
        self.generateRoofPiece(lv, random)
        self.generateLowerWall(lv, random)
        self.generateMiddleWall(lv, random)
        self.generateUpperWall(lv, random)
        for pillarX in range(0, 7):
            pillarZ = 0
            while pillarZ < 7:
                if pillarZ == 0  and  pillarX == 3:
                    pillarZ = 6
                bx = pillarX * 9
                bz = pillarZ * 9
                for w in range(0, 4):
                    for d in range(0, 4):
                        self.placeBlock(lv, BASE_LIGHT, bx + w, 0, bz + d)
                        self.fillColumnDown(lv, BASE_LIGHT, bx + w, -1, bz + d)
                if pillarX == 0  or  pillarX == 6:
                    pillarZ += 1
                    continue
                pillarZ += 6
        for i in range(0, 5):
            self.generateWaterBox(lv, -1 - i, 0 + i * 2, -1 - i, -1 - i, 23, 58 + i)
            self.generateWaterBox(lv, 58 + i, 0 + i * 2, -1 - i, 58 + i, 23, 58 + i)
            self.generateWaterBox(lv, 0 - i, 0 + i * 2, -1 - i, 57 + i, 23, -1 - i)
            self.generateWaterBox(lv, 0 - i, 0 + i * 2, 58 + i, 57 + i, 23, 58 + i)
        for child in self.childPieces:
            child.postProcess(lv, random)
    def generateWing(self, isFlipped, xoff, lv, random):
        sectionWidth = 24
        if self.chunkIntersects(chunkBB, xoff, 0, xoff + 23, 20):
            self.generateBox(lv, xoff + 0, 0, 0, xoff + 24, 0, 20, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, xoff + 0, 1, 0, xoff + 24, 10, 20)
            for i in range(0, 4):
                self.generateBox(lv, xoff + i, i + 1, i, xoff + i, i + 1, 20, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, xoff + i + 7, i + 5, i + 7, xoff + i + 7, i + 5, 20, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, xoff + 17 - i, i + 5, i + 7, xoff + 17 - i, i + 5, 20, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, xoff + 24 - i, i + 1, i, xoff + 24 - i, i + 1, 20, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, xoff + i + 1, i + 1, i, xoff + 23 - i, i + 1, i, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, xoff + i + 8, i + 5, i + 7, xoff + 16 - i, i + 5, i + 7, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, xoff + 4, 4, 4, xoff + 6, 4, 20, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, xoff + 7, 4, 4, xoff + 17, 4, 6, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, xoff + 18, 4, 4, xoff + 20, 4, 20, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, xoff + 11, 8, 11, xoff + 13, 8, 20, BASE_GRAY, BASE_GRAY, False)
            self.placeBlock(lv, DOT_DECO_DATA, xoff + 12, 9, 12)
            self.placeBlock(lv, DOT_DECO_DATA, xoff + 12, 9, 15)
            self.placeBlock(lv, DOT_DECO_DATA, xoff + 12, 9, 18)
            leftPos = xoff + (19 if isFlipped else 5)
            rightPos = xoff + (5 if isFlipped else 19)
            for z in range(20, 5 - 1, -3):
                self.placeBlock(lv, DOT_DECO_DATA, leftPos, 5, z)
            for z in range(19, 7 - 1, -3):
                self.placeBlock(lv, DOT_DECO_DATA, rightPos, 5, z)
            for i in range(0, 4):
                pos = (xoff + 24 - (17 - i * 3) if isFlipped else xoff + 17 - i * 3)
                self.placeBlock(lv, DOT_DECO_DATA, pos, 5, 5)
            self.placeBlock(lv, DOT_DECO_DATA, rightPos, 5, 5)
            self.generateBox(lv, xoff + 11, 1, 12, xoff + 13, 7, 12, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, xoff + 12, 1, 11, xoff + 12, 7, 13, BASE_GRAY, BASE_GRAY, False)
    def generateEntranceArchs(self, lv, random):
        if self.chunkIntersects(chunkBB, 22, 5, 35, 17):
            self.generateWaterBox(lv, 25, 0, 0, 32, 8, 20)
            for i in range(0, 4):
                self.generateBox(lv, 24, 2, 5 + i * 4, 24, 4, 5 + i * 4, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 22, 4, 5 + i * 4, 23, 4, 5 + i * 4, BASE_LIGHT, BASE_LIGHT, False)
                self.placeBlock(lv, BASE_LIGHT, 25, 5, 5 + i * 4)
                self.placeBlock(lv, BASE_LIGHT, 26, 6, 5 + i * 4)
                self.placeBlock(lv, LAMP_BLOCK, 26, 5, 5 + i * 4)
                self.generateBox(lv, 33, 2, 5 + i * 4, 33, 4, 5 + i * 4, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 34, 4, 5 + i * 4, 35, 4, 5 + i * 4, BASE_LIGHT, BASE_LIGHT, False)
                self.placeBlock(lv, BASE_LIGHT, 32, 5, 5 + i * 4)
                self.placeBlock(lv, BASE_LIGHT, 31, 6, 5 + i * 4)
                self.placeBlock(lv, LAMP_BLOCK, 31, 5, 5 + i * 4)
                self.generateBox(lv, 27, 6, 5 + i * 4, 30, 6, 5 + i * 4, BASE_GRAY, BASE_GRAY, False)
    def generateEntranceWall(self, lv, random):
        if self.chunkIntersects(chunkBB, 15, 20, 42, 21):
            self.generateBox(lv, 15, 0, 21, 42, 0, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 26, 1, 21, 31, 3, 21)
            self.generateBox(lv, 21, 12, 21, 36, 12, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 17, 11, 21, 40, 11, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 16, 10, 21, 41, 10, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 15, 7, 21, 42, 9, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 16, 6, 21, 41, 6, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 17, 5, 21, 40, 5, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 21, 4, 21, 36, 4, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 22, 3, 21, 26, 3, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 31, 3, 21, 35, 3, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 23, 2, 21, 25, 2, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 32, 2, 21, 34, 2, 21, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 28, 4, 20, 29, 4, 21, BASE_LIGHT, BASE_LIGHT, False)
            self.placeBlock(lv, BASE_LIGHT, 27, 3, 21)
            self.placeBlock(lv, BASE_LIGHT, 30, 3, 21)
            self.placeBlock(lv, BASE_LIGHT, 26, 2, 21)
            self.placeBlock(lv, BASE_LIGHT, 31, 2, 21)
            self.placeBlock(lv, BASE_LIGHT, 25, 1, 21)
            self.placeBlock(lv, BASE_LIGHT, 32, 1, 21)
            for i in range(0, 7):
                self.placeBlock(lv, BASE_BLACK, 28 - i, 6 + i, 21)
                self.placeBlock(lv, BASE_BLACK, 29 + i, 6 + i, 21)
            for i in range(0, 4):
                self.placeBlock(lv, BASE_BLACK, 28 - i, 9 + i, 21)
                self.placeBlock(lv, BASE_BLACK, 29 + i, 9 + i, 21)
            self.placeBlock(lv, BASE_BLACK, 28, 12, 21)
            self.placeBlock(lv, BASE_BLACK, 29, 12, 21)
            for i in range(0, 3):
                self.placeBlock(lv, BASE_BLACK, 22 - i * 2, 8, 21)
                self.placeBlock(lv, BASE_BLACK, 22 - i * 2, 9, 21)
                self.placeBlock(lv, BASE_BLACK, 35 + i * 2, 8, 21)
                self.placeBlock(lv, BASE_BLACK, 35 + i * 2, 9, 21)
            self.generateWaterBox(lv, 15, 13, 21, 42, 15, 21)
            self.generateWaterBox(lv, 15, 1, 21, 15, 6, 21)
            self.generateWaterBox(lv, 16, 1, 21, 16, 5, 21)
            self.generateWaterBox(lv, 17, 1, 21, 20, 4, 21)
            self.generateWaterBox(lv, 21, 1, 21, 21, 3, 21)
            self.generateWaterBox(lv, 22, 1, 21, 22, 2, 21)
            self.generateWaterBox(lv, 23, 1, 21, 24, 1, 21)
            self.generateWaterBox(lv, 42, 1, 21, 42, 6, 21)
            self.generateWaterBox(lv, 41, 1, 21, 41, 5, 21)
            self.generateWaterBox(lv, 37, 1, 21, 40, 4, 21)
            self.generateWaterBox(lv, 36, 1, 21, 36, 3, 21)
            self.generateWaterBox(lv, 33, 1, 21, 34, 1, 21)
            self.generateWaterBox(lv, 35, 1, 21, 35, 2, 21)
    def generateRoofPiece(self, lv, random):
        if self.chunkIntersects(chunkBB, 21, 21, 36, 36):
            self.generateBox(lv, 21, 0, 22, 36, 0, 36, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 21, 1, 22, 36, 23, 36)
            for i in range(0, 4):
                self.generateBox(lv, 21 + i, 13 + i, 21 + i, 36 - i, 13 + i, 21 + i, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 21 + i, 13 + i, 36 - i, 36 - i, 13 + i, 36 - i, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 21 + i, 13 + i, 22 + i, 21 + i, 13 + i, 35 - i, BASE_LIGHT, BASE_LIGHT, False)
                self.generateBox(lv, 36 - i, 13 + i, 22 + i, 36 - i, 13 + i, 35 - i, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 25, 16, 25, 32, 16, 32, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 25, 17, 25, 25, 19, 25, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 32, 17, 25, 32, 19, 25, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 25, 17, 32, 25, 19, 32, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 32, 17, 32, 32, 19, 32, BASE_LIGHT, BASE_LIGHT, False)
            self.placeBlock(lv, BASE_LIGHT, 26, 20, 26)
            self.placeBlock(lv, BASE_LIGHT, 27, 21, 27)
            self.placeBlock(lv, LAMP_BLOCK, 27, 20, 27)
            self.placeBlock(lv, BASE_LIGHT, 26, 20, 31)
            self.placeBlock(lv, BASE_LIGHT, 27, 21, 30)
            self.placeBlock(lv, LAMP_BLOCK, 27, 20, 30)
            self.placeBlock(lv, BASE_LIGHT, 31, 20, 31)
            self.placeBlock(lv, BASE_LIGHT, 30, 21, 30)
            self.placeBlock(lv, LAMP_BLOCK, 30, 20, 30)
            self.placeBlock(lv, BASE_LIGHT, 31, 20, 26)
            self.placeBlock(lv, BASE_LIGHT, 30, 21, 27)
            self.placeBlock(lv, LAMP_BLOCK, 30, 20, 27)
            self.generateBox(lv, 28, 21, 27, 29, 21, 27, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 27, 21, 28, 27, 21, 29, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 28, 21, 30, 29, 21, 30, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 30, 21, 28, 30, 21, 29, BASE_GRAY, BASE_GRAY, False)
    def generateLowerWall(self, lv, random):
        if self.chunkIntersects(chunkBB, 0, 21, 6, 58):
            self.generateBox(lv, 0, 0, 21, 6, 0, 57, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 0, 1, 21, 6, 7, 57)
            self.generateBox(lv, 4, 4, 21, 6, 4, 53, BASE_GRAY, BASE_GRAY, False)
            for i in range(0, 4):
                self.generateBox(lv, i, i + 1, 21, i, i + 1, 57 - i, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(23, 53, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 5, 5, z)
            self.placeBlock(lv, DOT_DECO_DATA, 5, 5, 52)
            for i in range(0, 4):
                self.generateBox(lv, i, i + 1, 21, i, i + 1, 57 - i, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 4, 1, 52, 6, 3, 52, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 5, 1, 51, 5, 3, 53, BASE_GRAY, BASE_GRAY, False)
        if self.chunkIntersects(chunkBB, 51, 21, 58, 58):
            self.generateBox(lv, 51, 0, 21, 57, 0, 57, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 51, 1, 21, 57, 7, 57)
            self.generateBox(lv, 51, 4, 21, 53, 4, 53, BASE_GRAY, BASE_GRAY, False)
            for i in range(0, 4):
                self.generateBox(lv, 57 - i, i + 1, 21, 57 - i, i + 1, 57 - i, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(23, 53, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 52, 5, z)
            self.placeBlock(lv, DOT_DECO_DATA, 52, 5, 52)
            self.generateBox(lv, 51, 1, 52, 53, 3, 52, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 52, 1, 51, 52, 3, 53, BASE_GRAY, BASE_GRAY, False)
        if self.chunkIntersects(chunkBB, 0, 51, 57, 57):
            self.generateBox(lv, 7, 0, 51, 50, 0, 57, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 7, 1, 51, 50, 10, 57)
            for i in range(0, 4):
                self.generateBox(lv, i + 1, i + 1, 57 - i, 56 - i, i + 1, 57 - i, BASE_LIGHT, BASE_LIGHT, False)
    def generateMiddleWall(self, lv, random):
        if self.chunkIntersects(chunkBB, 7, 21, 13, 50):
            self.generateBox(lv, 7, 0, 21, 13, 0, 50, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 7, 1, 21, 13, 10, 50)
            self.generateBox(lv, 11, 8, 21, 13, 8, 53, BASE_GRAY, BASE_GRAY, False)
            for i in range(0, 4):
                self.generateBox(lv, i + 7, i + 5, 21, i + 7, i + 5, 54, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(21, 45 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 12, 9, z)
        if self.chunkIntersects(chunkBB, 44, 21, 50, 54):
            self.generateBox(lv, 44, 0, 21, 50, 0, 50, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 44, 1, 21, 50, 10, 50)
            self.generateBox(lv, 44, 8, 21, 46, 8, 53, BASE_GRAY, BASE_GRAY, False)
            for i in range(0, 4):
                self.generateBox(lv, 50 - i, i + 5, 21, 50 - i, i + 5, 54, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(21, 45 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 45, 9, z)
        if self.chunkIntersects(chunkBB, 8, 44, 49, 54):
            self.generateBox(lv, 14, 0, 44, 43, 0, 50, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 14, 1, 44, 43, 10, 50)
            for x in range(12, 45 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, x, 9, 45)
                self.placeBlock(lv, DOT_DECO_DATA, x, 9, 52)
                if x != 12  and  x != 18  and  x != 24  and  x != 33  and  x != 39  and  x != 45:
                    continue
                self.placeBlock(lv, DOT_DECO_DATA, x, 9, 47)
                self.placeBlock(lv, DOT_DECO_DATA, x, 9, 50)
                self.placeBlock(lv, DOT_DECO_DATA, x, 10, 45)
                self.placeBlock(lv, DOT_DECO_DATA, x, 10, 46)
                self.placeBlock(lv, DOT_DECO_DATA, x, 10, 51)
                self.placeBlock(lv, DOT_DECO_DATA, x, 10, 52)
                self.placeBlock(lv, DOT_DECO_DATA, x, 11, 47)
                self.placeBlock(lv, DOT_DECO_DATA, x, 11, 50)
                self.placeBlock(lv, DOT_DECO_DATA, x, 12, 48)
                self.placeBlock(lv, DOT_DECO_DATA, x, 12, 49)
            for i in range(0, 3):
                self.generateBox(lv, 8 + i, 5 + i, 54, 49 - i, 5 + i, 54, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 11, 8, 54, 46, 8, 54, BASE_LIGHT, BASE_LIGHT, False)
            self.generateBox(lv, 14, 8, 44, 43, 8, 53, BASE_GRAY, BASE_GRAY, False)
    def generateUpperWall(self, lv, random):
        if self.chunkIntersects(chunkBB, 14, 21, 20, 43):
            self.generateBox(lv, 14, 0, 21, 20, 0, 43, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 14, 1, 22, 20, 14, 43)
            self.generateBox(lv, 18, 12, 22, 20, 12, 39, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 18, 12, 21, 20, 12, 21, BASE_LIGHT, BASE_LIGHT, False)
            for i in range(0, 4):
                self.generateBox(lv, i + 14, i + 9, 21, i + 14, i + 9, 43 - i, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(23, 39 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 19, 13, z)
        if self.chunkIntersects(chunkBB, 37, 21, 43, 43):
            self.generateBox(lv, 37, 0, 21, 43, 0, 43, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 37, 1, 22, 43, 14, 43)
            self.generateBox(lv, 37, 12, 22, 39, 12, 39, BASE_GRAY, BASE_GRAY, False)
            self.generateBox(lv, 37, 12, 21, 39, 12, 21, BASE_LIGHT, BASE_LIGHT, False)
            for i in range(0, 4):
                self.generateBox(lv, 43 - i, i + 9, 21, 43 - i, i + 9, 43 - i, BASE_LIGHT, BASE_LIGHT, False)
            for z in range(23, 39 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, 38, 13, z)
        if self.chunkIntersects(chunkBB, 15, 37, 42, 43):
            self.generateBox(lv, 21, 0, 37, 36, 0, 43, BASE_GRAY, BASE_GRAY, False)
            self.generateWaterBox(lv, 21, 1, 37, 36, 14, 43)
            self.generateBox(lv, 21, 12, 37, 36, 12, 39, BASE_GRAY, BASE_GRAY, False)
            for i in range(0, 4):
                self.generateBox(lv, 15 + i, i + 9, 43 - i, 42 - i, i + 9, 43 - i, BASE_LIGHT, BASE_LIGHT, False)
            for x in range(21, 36 + 1, 3):
                self.placeBlock(lv, DOT_DECO_DATA, x, 13, 38)


def place(lv, seed, cx, cz):
    r = Rand(0); r.set_large_feature_seed(seed, cx, cz)
    d = HORIZ[r.nextInt(4)]
    b = MonumentBuilding(r, cx * 16 - 29, cz * 16 - 29, d)
    dr = Rand(0); dr.set_decoration_seed(seed, cx * 16, cz * 16)
    b.postProcess(lv, dr)
    lv.add_start("minecraft:monument", cx, cz, [b.nbt()], b.bb)
    return b
