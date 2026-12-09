"""Plan drawings for the sinkhole access + the ancient city (no build): palette swatches, site plan, cross-section.
Run: python3 design/ancient_plan.py  -> design/out/ac_palettes.png, ac_site_plan.png, ac_section.png"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, "/home/user/mesa-town")
import render as Rn

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
F = lambda s, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", s)
BG = (24, 28, 36); INK = (235, 232, 220); DIM = (150, 155, 165)

# ------------------------------------------------------------------ palettes
PALETTES = [
    ("1  Deepslate + Cyan (classic deep-dark)", [
        ("walls", "deepslate_bricks"), ("trim", "polished_deepslate"), ("floors", "deepslate_tiles"),
        ("pillars", "polished_basalt"), ("roofs", "cobbled_deepslate"), ("wood", "dark_oak_planks"),
        ("glass", "cyan_stained_glass"), ("cloth", "cyan_wool"), ("cloth 2", "light_blue_wool"),
        ("light", "soul_lantern"), ("glow", "ochre_froglight"), ("accent", "sculk")]),
    ("2  Deepslate + Copper (warmer, lived-in)", [
        ("walls", "deepslate_bricks"), ("trim", "polished_deepslate"), ("floors", "deepslate_tiles"),
        ("pillars", "polished_basalt"), ("roofs", "oxidized_cut_copper"), ("wood", "spruce_planks"),
        ("glass", "light_blue_stained_glass"), ("cloth", "cyan_wool"), ("cloth 2", "orange_wool"),
        ("light", "copper_lantern"), ("glow", "pearlescent_froglight"), ("accent", "weathered_copper")]),
    ("3  Blackstone + Pale (stark, ceremonial)", [
        ("walls", "polished_blackstone_bricks"), ("trim", "chiseled_polished_blackstone"), ("floors", "deepslate_tiles"),
        ("pillars", "quartz_pillar"), ("roofs", "deepslate_tiles"), ("wood", "pale_oak_planks"),
        ("glass", "gray_stained_glass"), ("cloth", "light_gray_wool"), ("cloth 2", "cyan_wool"),
        ("light", "soul_lantern"), ("glow", "verdant_froglight"), ("accent", "sculk")]),
]

SW = {"deepslate_bricks": (72, 72, 74), "polished_deepslate": (74, 74, 77), "deepslate_tiles": (55, 55, 57),
      "polished_basalt": (98, 97, 102), "cobbled_deepslate": (78, 78, 82), "dark_oak_planks": (66, 43, 20),
      "cyan_stained_glass": (76, 127, 153), "cyan_wool": (21, 137, 145), "light_blue_wool": (58, 175, 217),
      "soul_lantern": (90, 200, 210), "ochre_froglight": (246, 233, 170), "sculk": (13, 30, 36),
      "oxidized_cut_copper": (80, 154, 128), "spruce_planks": (115, 85, 49), "light_blue_stained_glass": (102, 153, 216),
      "orange_wool": (240, 118, 19), "copper_lantern": (200, 130, 70), "pearlescent_froglight": (245, 225, 235),
      "weathered_copper": (108, 153, 110), "polished_blackstone_bricks": (48, 42, 49),
      "chiseled_polished_blackstone": (54, 49, 57), "quartz_pillar": (235, 230, 224), "pale_oak_planks": (227, 217, 214),
      "gray_stained_glass": (76, 76, 76), "light_gray_wool": (142, 142, 134), "verdant_froglight": (229, 244, 228)}

def palettes():
    W, row = 1700, 210
    im = Image.new("RGB", (W, 120 + row * len(PALETTES)), BG); d = ImageDraw.Draw(im)
    d.text((40, 30), "Ancient city - palette options (pick one, or mix)", fill=INK, font=F(34, True))
    d.text((40, 76), "approximate block colours; every option keeps sculk to small accents", fill=DIM, font=F(20))
    for i, (title, sw) in enumerate(PALETTES):
        y = 120 + i * row
        d.text((40, y + 6), title, fill=INK, font=F(24, True))
        for j, (role, b) in enumerate(sw):
            x = 40 + j * 136
            c = SW[b]
            d.rounded_rectangle((x, y + 44, x + 120, y + 134), 10, fill=c, outline=(0, 0, 0))
            d.text((x, y + 140), role, fill=INK, font=F(16, True))
            d.text((x, y + 160), b.replace("_", " ")[:17], fill=DIM, font=F(13))
    im.save(os.path.join(OUT, "ac_palettes.png"))

# ------------------------------------------------------------------ site plan (top-down, 1 px = 0.25 block -> 4 px/block)
def site_plan():
    S = 3.2; R = 330; W = int(2 * R * S) + 760; H = int(2 * R * S) + 140
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    ox, oy = R * S + 40, R * S + 110
    P = lambda x, z: (ox + x * S, oy + z * S)
    def circ(r, **k): d.ellipse((*P(-r, -r), *P(r, r)), **k)
    def rect(x0, z0, x1, z1, **k): d.rectangle((*P(x0, z0), *P(x1, z1)), **k)
    d.text((40, 24), "Ancient city 'Hollowmere' under the Red Spire sinkhole - site plan (draft)", fill=INK, font=F(30, True))
    d.text((40, 66), "top-down, north up, 1 grid square = 50 blocks; centre = maze centre (7500, 6900); cavern floor y -50", fill=DIM, font=F(18))
    circ(300, fill=(44, 46, 54), outline=(90, 92, 100), width=3)                  # cavern
    for g in range(-300, 301, 50):
        d.line((*P(g, -300), *P(g, 300)), fill=(52, 55, 64)); d.line((*P(-300, g), *P(300, g)), fill=(52, 55, 64))
    circ(88, outline=(240, 200, 120), width=3)                                     # oculus above
    circ(104, fill=None, outline=(110, 120, 135), width=6)                         # city wall
    # avenues
    for a in range(4):
        ang = a * math.pi / 2
        x1, z1 = 104 * math.sin(ang), -104 * math.cos(ang)
        d.line((*P(0, 0), *P(x1, z1)), fill=(95, 100, 112), width=int(7 * S))
    circ(50, outline=(95, 100, 112), width=int(6 * S))                             # ring avenue
    circ(34, fill=(70, 74, 86))                                                    # plaza
    circ(26, fill=(50, 90, 120))                                                   # reflecting moat
    circ(14, fill=(30, 32, 40), outline=(20, 150, 150), width=3)                   # dais
    rect(-11, -2, 11, 2, fill=(15, 100, 105))                                      # gate frame (plan view)
    zones = [  # (label, colour, x0,z0,x1,z1)
        ("Archive of Echoes", (120, 95, 150), -88, -88, -54, -56),
        ("Council House", (150, 120, 80), -50, -96, -10, -64),
        ("Hall of Silence (wool temple)", (110, 130, 160), -96, -50, -58, -10),
        ("Homes (NE quarter, ~18)", (90, 120, 95), 10, -96, 96, -10),
        ("Market hall + stalls", (170, 130, 70), 10, 10, 60, 50),
        ("Inn 'The Muffled Bell'", (160, 100, 80), 62, 10, 96, 40),
        ("Forge + workshops", (130, 80, 70), 40, 56, 90, 92),
        ("Homes (SW, ~10)", (90, 120, 95), -96, 10, -60, 60),
        ("Gardens: glow berries, moss, crops", (70, 140, 80), -58, 10, -12, 60),
        ("Baths + aqueduct", (60, 120, 160), -60, 62, -14, 96),
        ("Watch + arrival court", (120, 120, 130), -14, 64, 30, 100),
    ]
    for lab, c, x0, z0, x1, z1 in zones:
        rect(x0, z0, x1, z1, fill=c, outline=(20, 20, 20))
    # warden vault, outside the wall to the north-west
    vx, vz = -175, -150
    rect(vx - 18, vz - 18, vx + 18, vz + 18, fill=(230, 230, 230))
    rect(vx - 12, vz - 12, vx + 12, vz + 12, fill=(120, 190, 200))
    rect(vx - 7, vz - 7, vx + 7, vz + 7, fill=(20, 40, 48))
    d.line((*P(-74, -74), *P(vx + 18, vz + 18)), fill=(200, 200, 200), width=int(3 * S))    # carpeted causeway
    # arrival: descent tower on the south, lifts + stair, spiral road above
    tx, tz = 0, 92
    rect(tx - 7, tz - 7, tx + 7, tz + 7, fill=(200, 150, 90), outline=(255, 230, 180), width=2)
    d.arc((*P(-104, -104), *P(104, 104)), 30, 150, fill=(240, 200, 120), width=2)
    lx, lz = 0, -72
    circ_l = lambda: d.ellipse((*P(lx - 9, lz - 9), *P(lx + 9, lz + 9)), fill=(40, 110, 170), outline=(160, 210, 255), width=2)
    circ_l()
    # waterfall from the cavern wall to the baths
    d.line((*P(-290, 60), *P(-60, 80)), fill=(70, 140, 200), width=int(2.5 * S))
    # labels on the right
    lx0 = int(2 * R * S) + 70; y = 120
    d.text((lx0, y), "Key", fill=INK, font=F(24, True)); y += 40
    items = [((240, 200, 120), "oculus: the sinkhole opening in the cavern roof (176 wide)"),
             ((110, 120, 135), "low city wall, r 104 (~210 across, like a vanilla ancient city)"),
             ((15, 100, 105), "THE SILENT GATE: reinforced-deepslate portal frame, unlit"),
             ((50, 90, 120), "reflecting moat around the gate dais"),
             ((40, 110, 170), "Leap Pool (landing for the leap of faith, option C)"),
             ((200, 150, 90), "Descent Tower: lifts + stair up to the oculus lip"),
             ((120, 190, 200), "WARDEN VAULT: shrieker in a wool shell (see notes)"),
             ((200, 200, 200), "carpeted causeway to the vault (wool = silent)"),
             ((70, 140, 200), "aqueduct from a waterfall on the cavern wall")] + [(c, lab) for lab, c, *_ in zones]
    for c, lab in items:
        d.rectangle((lx0, y + 3, lx0 + 22, y + 21), fill=c, outline=(0, 0, 0))
        d.text((lx0 + 32, y), lab, fill=INK, font=F(16)); y += 30
    d.text((40, H - 40), "Draft only - sizes and positions will be tuned in the 3D model. Cavern 600 across; city ~210 across.", fill=DIM, font=F(16))
    im.save(os.path.join(OUT, "ac_site_plan.png"))

# ------------------------------------------------------------------ cross-section with the access options
def section():
    W, H = 2200, 1300
    im = Image.new("RGB", (W, H), (150, 190, 230)); d = ImageDraw.Draw(im)
    sx = 2.8; sy = 6.0; cx = W / 2; y_top = 150
    X = lambda r: cx + r * sx
    Y = lambda y: y_top + (90 - y) * sy
    rock = (150, 85, 55); deep = (70, 72, 80); cav = (34, 36, 44)
    d.rectangle((0, Y(71), W, H), fill=rock)
    d.rectangle((0, Y(0), W, H), fill=deep)
    d.rectangle((0, Y(-64), W, H), fill=(25, 25, 25))
    # cavern dome: floor -50, roof up to y 0 at the oculus
    pts = [(X(r), Y(-50 + 50 * math.sqrt(max(0, 1 - (r / 300) ** 2)))) for r in range(-300, 301, 5)]
    d.polygon(pts + [(X(300), Y(-50)), (X(-300), Y(-50))], fill=cav)
    # sinkhole: rim ledge r110 -> y66, ledge r~100 -> y50, shaft r88 down to the cavern roof
    sk = [(X(-110), Y(71)), (X(-110), Y(66)), (X(-101), Y(66)), (X(-101), Y(50)), (X(-88), Y(50)), (X(-88), Y(6)),
          (X(88), Y(6)), (X(88), Y(50)), (X(101), Y(50)), (X(101), Y(66)), (X(110), Y(66)), (X(110), Y(71))]
    d.polygon(sk + [(X(110), Y(71))], fill=(150, 190, 230))
    d.rectangle((X(-88), Y(6), X(88), Y(-2)), fill=(150, 190, 230))
    # light shaft
    d.polygon([(X(-88), Y(0)), (X(88), Y(0)), (X(70), Y(-50)), (X(-70), Y(-50))], fill=(60, 64, 70))
    # city silhouette
    import random; rnd = random.Random(4)
    for r in range(-104, 105, 8):
        if abs(r) < 30:
            continue
        h = rnd.randint(8, 22)
        d.rectangle((X(r), Y(-50 + h), X(r + 7), Y(-50)), fill=(95, 100, 115))
    d.rectangle((X(-14), Y(-46), X(14), Y(-50)), fill=(80, 84, 96))                      # dais
    d.rectangle((X(-11), Y(-24), X(11), Y(-46)), outline=(20, 160, 160), width=6)        # gate frame
    d.rectangle((X(-26), Y(-49), X(-14), Y(-50)), fill=(50, 110, 170)); d.rectangle((X(14), Y(-49), X(26), Y(-50)), fill=(50, 110, 170))
    # surface town
    for r in list(range(-330, -120, 14)) + list(range(120, 330, 14)):
        h = rnd.randint(6, 14); d.rectangle((X(r), Y(71 + h), X(r + 10), Y(71)), fill=(190, 150, 110))
    f = F(18, True); g = F(15)
    def lab(x, y, t, sub=None, col=(255, 240, 200)):
        tw = d.textlength(t, font=f); tw2 = d.textlength(sub, font=g) if sub else 0
        ww = max(tw, tw2) + 16
        d.rounded_rectangle((x, y, x + ww, y + (46 if sub else 28)), 6, fill=(30, 32, 40))
        d.text((x + 8, y + 4), t, fill=col, font=f)
        if sub:
            d.text((x + 8, y + 26), sub, fill=(200, 200, 200), font=g)
    # A spiral road along the shaft wall (drawn as switchbacks on the far wall)
    for k in range(6):
        y0 = 66 - k * 11; y1 = y0 - 11
        xa, xb = (X(-86), X(-40)) if k % 2 == 0 else (X(-40), X(-86))
        d.line((xa, Y(y0), xb, Y(y1)), fill=(255, 210, 120), width=5)
    lab(X(-300), Y(52), "A  Spiral cliff road", "5 wide, rails, lanterns; walk/ride both ways")
    # B lifts in the descent tower
    d.rectangle((X(-6) + 0, Y(6), X(6), Y(-50)), fill=(200, 150, 90), outline=(255, 230, 180), width=3)
    d.line((X(-2), Y(4), X(-2), Y(-48)), fill=(90, 170, 255), width=6); d.line((X(2), Y(4), X(2), Y(-48)), fill=(255, 120, 60), width=6)
    d.line((X(6), Y(6), X(88), Y(6)), fill=(200, 150, 90), width=6)
    lab(X(10), Y(-2), "B  Descent Tower", "bubble lifts: soul sand up / magma down (~10 s)")
    # C leap
    d.line((X(88), Y(50), X(60), Y(50)), fill=(255, 255, 255), width=5)
    d.line((X(60), Y(49), X(60), Y(-49)), fill=(255, 255, 255), width=1)
    d.rectangle((X(52), Y(-47), X(68), Y(-50)), fill=(50, 110, 170))
    lab(X(130), Y(30), "C  Leap of Faith", "diving board -> 100-block drop into a pool (down only)")
    # D hidden stair
    pts = []
    for i in range(0, 60):
        y = 71 - i * 2.05; r = 140 + 8 * math.sin(i * 0.9)
        pts.append((X(r), Y(y)))
    d.line(pts, fill=(255, 255, 140), width=4)
    lab(X(150), Y(-20), "D  Stair in the rock", "enclosed spiral stair, town -> city gate, iron doors")
    # E minecart
    pts = [(X(-170 + 12 * math.sin(i * 0.7)), Y(71 - i * 2.0)) for i in range(61)]
    d.line(pts, fill=(200, 200, 200), width=3)
    lab(X(-330), Y(-5), "E  Minecart spiral", "rail tunnel with stations at both ends")
    # F headframe
    d.rectangle((X(-118), Y(90), X(-108), Y(66)), outline=(120, 80, 40), width=4)
    lab(X(-250), Y(98), "F  Mine headframe", "timber tower + scaffolding column (rustic, slow)")
    # scale labels
    for yy, t in ((71, "surface y 71"), (6, "cavern roof / oculus y ~0-6"), (-50, "city floor y -50"), (-64, "bedrock y -64")):
        d.text((W - 300, Y(yy) - 22), t, fill=(255, 255, 255), font=F(16, True))
    d.rounded_rectangle((20, 20, 1480, 100), 10, fill=(30, 32, 40))
    d.text((36, 28), "Sinkhole -> ancient city: cross-section with the access options (draft, not to exact scale)", fill=(255, 240, 200), font=F(26, True))
    d.text((36, 66), "the sinkhole shaft opens through the cavern roof as an 'oculus'; daylight falls on the Silent Gate plaza", fill=(200, 200, 200), font=F(17))
    im.save(os.path.join(OUT, "ac_section.png"))

if __name__ == "__main__":
    palettes(); site_plan(); section(); print("ok")
