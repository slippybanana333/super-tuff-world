import pickle, sys, numpy as np
from mc import World
import render as R
D='/home/user/mesa-town/'
m=pickle.load(open(D+'.meta.pkl','rb'))
w=World(600,600,-12,75); w.v=np.load(D+'.vol.npy'); w.pal=m['pal']; w.idx={b:i for i,b in enumerate(w.pal)}
which=sys.argv[1:] or ['top','hall','lower','slums']
if 'top' in which: R.topdown(w, D+'map.png', 2, 'Canyon Cliff City - 600x600')
if 'hall' in which: R.iso(w, 240, 240, 360, 400, D+'upper_city.png', 4, None, -4, 'Upper city: town hall, villas, inner wall, grand stair')
if 'lower' in which: R.iso(w, 360, 230, 470, 400, D+'lower_city.png', 4, None, -4, 'Lower city (east)')
if 'slums' in which: R.iso(w, 120, 420, 260, 560, D+'slums.png', 3, None, -4, 'Outer wall + slums (south-west)')
if 'cut' in which:
    R.iso(w, 284, 284, 318, 322, D+'hall_cut.png', 10, 39, 28, 'Town hall interior (cut at y=39)')
