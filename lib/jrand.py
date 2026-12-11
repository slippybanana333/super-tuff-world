"""Exact ports of Minecraft's LegacyRandomSource (java.util.Random LCG) and WorldgenRandom seeding."""
import math
M48 = (1 << 48) - 1
def _s64(v):
    v &= (1 << 64) - 1
    return v - (1 << 64) if v >> 63 else v
def _s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v

class JRandom:
    def __init__(self, seed=0):
        self.set_seed(seed)
    def set_seed(self, seed):
        self.seed = (seed ^ 0x5DEECE66D) & M48
    def next(self, bits):
        self.seed = (self.seed * 25214903917 + 11) & M48
        return _s32(self.seed >> (48 - bits))
    def next_int(self, bound=None):
        if bound is None:
            return self.next(32)
        if bound <= 0:
            raise ValueError("bound must be positive")
        if bound & (bound - 1) == 0:
            return _s32((bound * self.next(31)) >> 31)
        while True:
            bits = self.next(31); val = bits % bound
            if bits - val + (bound - 1) < (1 << 31):
                return val
    def next_long(self):
        return _s64((self.next(32) << 32) + self.next(32))
    def next_bool(self):
        return self.next(1) != 0
    def next_float(self):
        return self.next(24) * 5.9604645e-08
    def next_double(self):
        return ((self.next(26) << 27) + self.next(27)) * 1.1102230246251565e-16
    def fork(self):
        return JRandom(self.next_long())
    def next_int_between(self, a, b):           # inclusive (RandomSource.nextIntBetweenInclusive)
        return self.next_int(b - a + 1) + a
    # WorldgenRandom seeding
    def set_large_feature_seed(self, seed, cx, cz):
        self.set_seed(seed); a = self.next_long(); b = self.next_long()
        self.set_seed(_s64(cx * a) ^ _s64(cz * b) ^ seed)
    def set_large_feature_with_salt(self, seed, x, z, salt):
        self.set_seed(_s64(x * 341873128712 + z * 132897987541 + seed + salt))
    def set_decoration_seed(self, seed, cx, cz):
        self.set_seed(seed); a = self.next_long() | 1; b = self.next_long() | 1
        r = _s64(_s64(cx * a) + _s64(cz * b)) ^ seed
        self.set_seed(r); return r
    def set_feature_seed(self, seed, index, step):
        self.set_seed(_s64(seed + index + 10000 * step))

def java_round(x):
    return math.floor(x + 0.5)

def stronghold_rings_flat(count=128, distance=32, spread=3, biome_ok=True):
    """ChunkGeneratorStructureState.generateRingPositions for a FLAT world (concentricRingsSeed = 0) with a fixed biome
    that is in #stronghold_biased_to (FixedBiomeSource.findBiomeHorizontal, findClosest=false, radius 112)."""
    r = JRandom(0)
    angle = r.next_double() * math.pi * 2.0
    pos_in_circle = 0; circle = 0; out = []
    for i in range(count):
        dist = (4 * distance + distance * circle * 6) + (r.next_double() - 0.5) * (distance * 2.5)
        ix = java_round(math.cos(angle) * dist); iz = java_round(math.sin(angle) * dist)
        bs = r.fork()
        if biome_ok:
            bx = ix * 16 + 8 - 112 + bs.next_int(225); bz = iz * 16 + 8 - 112 + bs.next_int(225)
            out.append((bx >> 4, bz >> 4, circle))
        else:
            out.append((ix, iz, circle))
        angle += math.pi * 2 / spread
        pos_in_circle += 1
        if pos_in_circle == spread:
            pos_in_circle = 0; circle += 1
            spread += 2 * spread // (circle + 1)
            spread = min(spread, count - i)
            angle += r.next_double() * math.pi * 2.0
    return out
