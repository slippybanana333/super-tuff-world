import time; t=time.time()
from mc import World
import terrain, render
w = World(600, 600, -12, 75)
Hm, hood, bands = terrain.generate(w)
print("terrain", round(time.time()-t,1), "s, palette", len(w.pal), "hoodoos", len(hood))
render.topdown(w, "t_top.png", scale=1, title="terrain test")
render.iso(w, 300, 330, 420, 420, "t_iso.png", S=5)
print("done", round(time.time()-t,1))
