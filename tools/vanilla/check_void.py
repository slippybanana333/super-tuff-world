"""Check that a chunk generated past the border (after level_void.py) is empty: python3 check_void.py <world> <x> <z>"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import anvil as A

world, x, z = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
c = A.AnvilWorld(world).chunk(x >> 4, z >> 4, create=False)
if c is None:
    sys.exit(f"VOID CHECK FAILED: chunk at {x},{z} was not generated")
blocks = set()
for s in c["sections"]:
    pal, idx = A.section_blocks(s)
    blocks |= {pal[i].split("[")[0] for i in set(idx.tolist())}
print(f"chunk at {x},{z}: status {c.get('Status')}, blocks {sorted(blocks)}")
if blocks - {"air", "cave_air", "void_air"}:
    sys.exit("VOID CHECK FAILED: the chunk past the border is not empty")
print("VOID CHECK OK")
