"""Repack the extracted world folder into as few zips as possible, each under GitHub's 2 GiB asset limit."""
import os, sys, zipfile
src, out_prefix = sys.argv[1], sys.argv[2]   # src = dir that contains the "world" folder
LIMIT = int(1.90e9)                          # compressed bytes per zip (GitHub limit is 2 GiB = 2.147e9)
files = []
for root, _, names in os.walk(src):
    for n in names:
        p = os.path.join(root, n)
        files.append((os.path.relpath(p, src), p))
files.sort()
part, z, made = 0, None, []
def new():
    global part, z
    part += 1
    name = f"{out_prefix}{part}.zip"
    made.append(name)
    z = zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True)
new()
for arc, p in files:
    if z.fp.tell() + os.path.getsize(p) > LIMIT and z.namelist():
        z.close(); new()
    z.write(p, arc)
z.close()
for m in made:
    sz = os.path.getsize(m)
    print(m, sz)
    assert sz < 2_100_000_000, m
assert sum(os.path.getsize(m) for m in made) > 3_000_000_000, "release zips too small: world folder not found"
assert all(a.startswith("world/") for a, _ in files), "unexpected paths"
