"""Pack the finished world into independent zip parts (< 1.9 GB each) for a GitHub release.
python3 tools/package_world.py <world_dir> <out_dir>
Every part is a normal zip with paths starting "Super Tuff World/"; extract ALL parts into the same folder (saves/).
Part 1 holds level.dat + small files; the rest hold region files. Writes SHA256SUMS.txt.
"""
import os, sys, zipfile, hashlib
LIMIT = int(os.environ.get("PART_MB", "1900")) * 1024 * 1024     # raw bytes per part (region files zip to ~50%)

def main(world, out):
    os.makedirs(out, exist_ok=True)
    root = os.path.basename(os.path.normpath(world))
    files = []
    for d, _, fs in os.walk(world):
        for f in fs:
            if f == "session.lock": continue
            p = os.path.join(d, f); files.append((os.path.getsize(p), p))
    small = sorted([f for f in files if not f[1].endswith(".mca")], key=lambda t: t[1])
    big = sorted([f for f in files if f[1].endswith(".mca")], key=lambda t: t[1])
    parts, cur, size = [], list(small), sum(s for s, _ in small)
    for s, p in big:
        if size + s > LIMIT and cur:
            parts.append(cur); cur, size = [], 0
        cur.append((s, p)); size += s
    if cur: parts.append(cur)
    sums = []
    for i, part in enumerate(parts, 1):
        zp = os.path.join(out, f"super-tuff-world.part{i:02d}of{len(parts):02d}.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for _, p in part:
                z.write(p, os.path.join(root, os.path.relpath(p, world)))
        h = hashlib.sha256()
        with open(zp, "rb") as f:
            for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
        sums.append(f"{h.hexdigest()}  {os.path.basename(zp)}")
        print(f"{os.path.basename(zp)}: {len(part)} files, {os.path.getsize(zp) / 1e9:.2f} GB", flush=True)
    open(os.path.join(out, "SHA256SUMS.txt"), "w").write("\n".join(sums) + "\n")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
