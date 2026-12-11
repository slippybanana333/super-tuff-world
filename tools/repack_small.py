"""Repack an extracted world into standalone zips under LIMIT bytes each (whole files only, every zip opens on its own).
   python3 repack_small.py <dir containing world/> <out prefix> [limit MB]"""
import os, sys, zipfile
src, prefix = sys.argv[1], sys.argv[2]
LIMIT = int(float(sys.argv[3]) * 1e6) if len(sys.argv) > 3 else 95_000_000
files = []
for root, _, names in os.walk(src):
    for n in names:
        p = os.path.join(root, n)
        files.append((os.path.relpath(p, src), p))
assert files and all(a.startswith("world/") for a, _ in files), "world folder not found"
# level.dat and other small files first (part 001), then region/entities/poi
files.sort(key=lambda t: (t[0].endswith(".mca"), t[0]))
total_in = sum(os.path.getsize(p) for _, p in files)
part, z, made = 0, None, []
def new():
    global part, z
    part += 1
    name = f"{prefix}{part:03d}.zip"; made.append(name)
    z = zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True)
new()
for arc, p in files:
    if z.namelist() and z.fp.tell() + os.path.getsize(p) + 4096 > LIMIT:
        z.close(); new()
    z.write(p, arc)
    os.remove(p)                       # free disk as we go
z.close()
for m in made:
    sz = os.path.getsize(m); assert sz < LIMIT + 2_000_000, (m, sz)
    with zipfile.ZipFile(m) as t: assert t.testzip() is None, m
n_out = sum(len(zipfile.ZipFile(m).namelist()) for m in made)
assert n_out == len(files), (n_out, len(files))
print(f"{len(files)} files, {total_in/1e9:.2f} GB -> {len(made)} zips, max {max(map(os.path.getsize, made))/1e6:.1f} MB")
