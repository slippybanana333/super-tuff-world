from PIL import Image, ImageDraw, ImageFont
import math, random
rnd = random.Random(3)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf"
big, mid, small = ImageFont.truetype(F % "-Bold", 24), ImageFont.truetype(F % "-Bold", 16), ImageFont.truetype(F % "", 13)
S = 3; N = 260
img = Image.new("RGB", (N * S + 300, N * S + 60), (40, 32, 28)); d = ImageDraw.Draw(img)
o = 40; C = N / 2
def circ(r, **k): d.ellipse((o + (C - r) * S, o + (C - r) * S, o + (C + r) * S, o + (C + r) * S), **k)
d.rectangle((o, o, o + N * S, o + N * S), fill=(176, 96, 52))            # mesa terrain
for i in range(9):                                                         # plateaus / hoodoos
    a = rnd.uniform(0, 6.28); r = rnd.uniform(112, 125); rr = rnd.uniform(6, 14)
    x, y = C + r * math.cos(a), C + r * math.sin(a)
    d.ellipse((o + (x - rr) * S, o + (y - rr) * S, o + (x + rr) * S, o + (y + rr) * S), fill=(150, 70, 40), outline=(120, 55, 30))
d.line([(o, o + 200 * S), (o + 70 * S, o + 235 * S), (o + 130 * S, o + 245 * S), (o + N * S, o + 250 * S)], fill=(70, 130, 190), width=14)  # river
circ(108, fill=(120, 96, 70))                                             # slums ring
for i in range(16):
    a = i / 16 * 6.28 + 0.2; r = rnd.uniform(96, 104)
    x, y = C + r * math.cos(a), C + r * math.sin(a)
    d.rectangle((o + (x - 3) * S, o + (y - 3) * S, o + (x + 3) * S, o + (y + 3) * S), fill=(90, 70, 50))
circ(90, fill=(150, 120, 90), outline=(60, 50, 45), width=10)              # outer wall + lower city
for i in range(26):
    a = i / 26 * 6.28; r = 58 + (i % 2) * 18
    x, y = C + r * math.cos(a), C + r * math.sin(a)
    d.rectangle((o + (x - 4) * S, o + (y - 4) * S, o + (x + 4) * S, o + (y + 4) * S), fill=(110, 80, 55))
circ(45, fill=(215, 200, 160), outline=(70, 60, 55), width=10)             # inner wall + upper city
for i in range(12):
    a = i / 12 * 6.28; r = 32
    x, y = C + r * math.cos(a), C + r * math.sin(a)
    d.rectangle((o + (x - 5) * S, o + (y - 5) * S, o + (x + 5) * S, o + (y + 5) * S), fill=(230, 215, 180), outline=(150, 130, 100))
d.rectangle((o + (C - 11) * S, o + (C - 11) * S, o + (C + 11) * S, o + (C + 11) * S), fill=(240, 200, 60), outline=(120, 90, 20), width=3)
for ang in (math.pi / 2,):                                                 # main road
    pass
d.line([(o + C * S, o + (C + 11) * S), (o + C * S, o + N * S)], fill=(205, 170, 120), width=12)
for r, lab in ((45, "inner gate"), (90, "outer gate")):
    d.rectangle((o + (C - 5) * S, o + (C + r - 3) * S, o + (C + 5) * S, o + (C + r + 3) * S), fill=(30, 25, 22))
d.text((o + (C - 16) * S, o + (C - 3) * S), "TOWN HALL", fill=(40, 30, 10), font=mid)
d.text((o + (C - 13) * S, o + (C - 30) * S), "UPPER CITY", fill=(60, 50, 30), font=mid)
d.text((o + (C - 13) * S, o + (C - 70) * S), "LOWER CITY", fill=(30, 25, 20), font=mid)
d.text((o + (C - 9) * S, o + (C - 100) * S), "SLUMS", fill=(240, 230, 220), font=mid)
d.text((o + 10 * S, o + 10 * S), "MESA TERRAIN: plateaus, hoodoos, canyons", fill=(255, 235, 210), font=small)
d.text((o + 150 * S, o + 238 * S), "river / dry wash", fill=(220, 235, 255), font=small)
d.text((20, 6), "Proposed layout (~260 x 260 incl. terrain, top-down)", fill=(255, 255, 255), font=big)
lx = o + N * S + 20; ly = o + 20
for col, t1, t2 in (((240, 200, 60), "Town hall", "on the highest point"),
                    ((230, 215, 180), "Upper city", "~12 villas & mansions"),
                    ((70, 60, 55), "Inner wall", "gate + guard towers"),
                    ((110, 80, 55), "Lower city", "~25 homes, shops, workshops"),
                    ((60, 50, 45), "Outer wall", "main gate"),
                    ((90, 70, 50), "Slums", "~15 shacks outside walls"),
                    ((150, 70, 40), "Terrain", "mesas, hoodoos, river")):
    d.rectangle((lx, ly, lx + 24, ly + 24), fill=col, outline=(0, 0, 0))
    d.text((lx + 32, ly - 2), t1, fill=(255, 255, 255), font=mid); d.text((lx + 32, ly + 17), t2, fill=(200, 190, 180), font=small)
    ly += 56
d.text((lx, ly + 10), "Upper city sits on a raised\nmesa plateau (~10 blocks up),\nthe wall runs along the cliff\nedge. Lower city on the slope,\nslums on the flats outside.", fill=(230, 220, 210), font=small)
img.save("layout.png")
