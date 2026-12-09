"""Download the vanilla server jar for VERSION from Mojang (not committed: Mojang's files stay out of the repo)
and unpack the inner jar. Usage: python3 tools/get_vanilla.py [version]  -> prints the inner jar path.
Cache: ~/.cache/super-tuff-world/<version>/"""
import hashlib, io, json, os, sys, urllib.request, zipfile
VERSION = sys.argv[1] if len(sys.argv) > 1 else "1.21.11"
CACHE = os.path.expanduser(f"~/.cache/super-tuff-world/{VERSION}")
def get(url): return urllib.request.urlopen(url, timeout=120).read()
def jar_path(version=VERSION):
    cache = os.path.expanduser(f"~/.cache/super-tuff-world/{version}")
    inner = os.path.join(cache, "server-inner.jar")
    if os.path.exists(inner):
        return inner
    os.makedirs(cache, exist_ok=True)
    man = json.loads(get("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"))
    v = next(v for v in man["versions"] if v["id"] == version)
    meta = json.loads(get(v["url"]))
    d = meta["downloads"]["server"]
    data = get(d["url"])
    assert hashlib.sha1(data).hexdigest() == d["sha1"], "sha1 mismatch"
    open(os.path.join(cache, "server.jar"), "wb").write(data)
    z = zipfile.ZipFile(io.BytesIO(data))
    nested = [n for n in z.namelist() if n.startswith("META-INF/versions/") and n.endswith(".jar")]
    open(inner, "wb").write(z.read(nested[0]) if nested else data)
    return inner
if __name__ == "__main__":
    p = jar_path()
    vj = json.loads(zipfile.ZipFile(p).read("version.json"))
    print(p); print("world_version (DataVersion):", vj["world_version"], "name:", vj["name"])
