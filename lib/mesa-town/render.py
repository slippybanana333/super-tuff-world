"""Top-down map and isometric region renders."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from mc import name

COL = [
    ("polished_granite", (178, 120, 98)), ("granite", (154, 106, 89)), ("brick", (150, 74, 58)), ("mud_brick", (137, 104, 79)),
    ("white_terracotta", (209, 178, 161)), ("light_gray_terracotta", (135, 107, 98)), ("orange_terracotta", (161, 83, 37)),
    ("yellow_terracotta", (186, 133, 35)), ("brown_terracotta", (77, 51, 36)), ("red_terracotta", (143, 61, 47)),
    ("black_terracotta", (37, 23, 16)), ("cyan_terracotta", (86, 91, 91)), ("terracotta", (152, 94, 68)),
    ("glazed", (60, 130, 150)), ("cut_red_sandstone", (189, 101, 50)), ("smooth_red_sandstone", (181, 98, 31)),
    ("chiseled_red_sandstone", (183, 96, 39)), ("red_sandstone", (186, 99, 29)), ("red_sand", (190, 102, 33)),
    ("smooth_sandstone", (223, 214, 170)), ("sandstone", (216, 203, 155)), ("sand", (219, 207, 163)),
    ("coarse_dirt", (119, 85, 59)), ("grass_block", (110, 160, 70)), ("dirt_path", (148, 122, 66)), ("farmland", (100, 70, 45)),
    ("water", (60, 110, 210)), ("mud_brick", (137, 103, 79)), ("packed_mud", (142, 107, 80)),
    ("stripped_acacia", (174, 92, 59)), ("acacia_log", (103, 96, 86)), ("acacia_leaves", (90, 140, 50)),
    ("jungle_leaves", (60, 150, 40)), ("leaves", (80, 140, 60)), ("acacia", (168, 90, 50)),
    ("stripped_jungle", (171, 132, 84)), ("jungle_log", (85, 68, 25)), ("jungle", (160, 115, 81)),
    ("stripped_dark_oak", (72, 56, 36)), ("dark_oak", (66, 43, 20)), ("spruce", (115, 85, 49)), ("birch", (196, 176, 118)),
    ("oak", (162, 130, 78)), ("mangrove", (117, 54, 48)), ("bamboo", (193, 173, 80)),
    ("glass", (190, 225, 240)), ("lantern", (250, 200, 90)), ("chain", (60, 60, 70)), ("iron", (200, 200, 205)),
    ("wheat", (220, 190, 70)), ("carrots", (230, 140, 40)), ("potatoes", (190, 170, 80)), ("beetroots", (160, 40, 50)),
    ("cactus", (80, 130, 50)), ("dead_bush", (130, 95, 50)), ("sugar_cane", (140, 190, 90)),
    ("lily_pad", (40, 120, 40)), ("bed", (180, 60, 50)), ("wool", (200, 60, 50)), ("carpet", (170, 60, 45)),
    ("bookshelf", (150, 100, 60)), ("barrel", (130, 96, 54)), ("hay", (200, 170, 40)), ("gold", (240, 200, 50)),
    ("copper", (192, 107, 79)), ("stone", (125, 125, 125)), ("cobble", (110, 110, 110)), ("gravel", (130, 125, 122)),
    ("scaffolding", (200, 170, 100)), ("flower_pot", (120, 70, 50)), ("potted", (120, 70, 50)), ("bell", (240, 200, 50)),
    ("campfire", (230, 140, 40)), ("ladder", (150, 115, 65)), ("poppy", (200, 40, 40)), ("dandelion", (240, 220, 40)),
    ("cornflower", (70, 100, 220)), ("allium", (180, 110, 220)), ("short_grass", (110, 160, 70)), ("fern", (90, 140, 60)),
]
SMALL = ("banner", "lantern", "chain", "flower_pot", "potted", "dead_bush", "poppy", "dandelion", "cornflower", "allium",
         "short_grass", "fern", "bell", "button", "lever", "sugar_cane", "rod")
THIN = ("carpet", "wheat", "carrots", "potatoes", "beetroots", "lily_pad", "pressure_plate", "rail")

_cache = {}
DYES = [("light_blue", (58, 175, 217)), ("light_gray", (142, 142, 134)), ("white", (234, 236, 237)), ("orange", (240, 118, 19)),
        ("magenta", (189, 68, 179)), ("yellow", (248, 197, 39)), ("lime", (112, 185, 25)), ("pink", (237, 141, 172)),
        ("gray", (62, 68, 71)), ("cyan", (21, 137, 145)), ("purple", (121, 42, 172)), ("blue", (53, 57, 157)),
        ("brown", (114, 71, 40)), ("green", (84, 109, 27)), ("red", (160, 39, 34)), ("black", (20, 21, 25))]
EXTRA = [("tube_coral", (50, 85, 210)), ("brain_coral", (205, 90, 160)), ("bubble_coral", (165, 30, 165)),
         ("fire_coral", (200, 40, 45)), ("horn_coral", (215, 200, 65)), ("sea_pickle", (110, 125, 60)),
         ("kelp", (70, 110, 40)), ("seagrass", (60, 130, 40)), ("packed_ice", (140, 180, 245)), ("blue_ice", (115, 165, 250)),
         ("snow_block", (245, 250, 250)), ("powder_snow", (245, 250, 250)), ("snow", (245, 250, 250)), ("ice", (165, 195, 245)), ("bubble_column", (60, 90, 220)), ("clay", (160, 165, 178)),
         ("calcite", (223, 224, 220)), ("dark_prismarine", (51, 91, 75)), ("prismarine", (99, 156, 151)), ("warped", (43, 104, 99)),
         ("composter", (112, 70, 31)), ("decorated_pot", (150, 80, 50)), ("amethyst", (133, 97, 191)), ("anvil", (70, 70, 70)),
         ("cauldron", (60, 60, 60)), ("brewing", (110, 90, 60)), ("stonecutter", (120, 120, 120)), ("loom", (140, 110, 80)),
         ("lectern", (160, 120, 70)), ("smoker", (90, 85, 80)), ("beehive", (200, 160, 80)), ("target", (230, 200, 190)),
         ("cartography", (100, 80, 60)), ("melon", (110, 145, 30)), ("pumpkin", (200, 120, 20)), ("azalea", (100, 130, 50)),
         ("packed_mud", (142, 106, 79)), ("mud_brick", (137, 103, 79)), ("mud", (60, 57, 60)), ("lightning_rod", (200, 110, 80)), ("chiseled_sandstone", (216, 203, 155)),
         ("cut_sandstone", (217, 206, 159)), ("smooth_sandstone", (223, 214, 170)),
         ("trial_spawner", (60, 80, 95)), ("vault", (70, 85, 95)), ("tuff", (108, 109, 102)), ("hopper", (70, 70, 72)),
         ("ochre_froglight", (245, 228, 160)), ("comparator", (165, 160, 155)), ("repeater", (165, 160, 155)),
         ("piston", (150, 130, 95)), ("candle", (230, 220, 180)),
         ("trapped_chest", (160, 110, 40)), ("chest", (160, 110, 40)), ("barrel", (125, 90, 50)), ("iron_door", (190, 190, 195)),
         ("lever", (120, 110, 100)), ("lectern", (170, 125, 75)), ("jukebox", (110, 70, 50)), ("note_block", (110, 70, 50)),
         ("hay_block", (200, 170, 50)), ("bed", (180, 40, 40)), ("grindstone", (140, 140, 140)), ("smithing", (60, 60, 70)),
         ("enchanting", (90, 30, 40)), ("brewing", (110, 90, 60)), ("end_rod", (240, 240, 230)), ("magma", (150, 60, 20))]
def color(b):
    n = name(b)
    if n in _cache:
        return _cache[n]
    c = (255, 0, 255)
    if any(k in n for k in ("wool", "carpet", "banner", "stained_glass", "concrete", "_bed", "candle")):
        for k, v in DYES:
            if n.startswith(k):
                _cache[n] = v; return v
    for k, v in EXTRA:
        if k in n:
            _cache[n] = v; return v
    for k, v in COL:
        if k in n:
            c = v; break
    _cache[n] = c
    return c

def topdown(w, path, scale=2, title=None):
    W, H, L = w.v.shape
    nz = w.v != 0
    topi = H - 1 - np.argmax(nz[:, ::-1, :], axis=1)
    has = nz.any(axis=1)
    ids = np.take_along_axis(w.v, topi[:, None, :], axis=1)[:, 0, :]
    lut = np.array([color(b) for b in w.pal], np.float32)
    rgb = lut[ids]
    hgt = topi.astype(np.float32)
    shade = np.zeros_like(hgt); shade[1:, 1:] = (hgt[1:, 1:] - hgt[:-1, :-1])
    rgb *= np.clip(1 + shade[..., None] * 0.08, 0.6, 1.3)
    rgb *= (0.85 + 0.15 * (hgt / H))[..., None]
    rgb[~has] = (30, 30, 30)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2))   # rows = z
    img = img.resize((W * scale, L * scale), Image.NEAREST)
    if title:
        d = ImageDraw.Draw(img)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        d.rectangle((0, 0, d.textlength(title, font=f) + 24, 42), fill=(0, 0, 0))
        d.text((12, 7), title, fill=(255, 255, 255), font=f)
    img.save(path)

def iso(w, x0, z0, x1, z1, path, S=8, ycut=None, ymin=None, title=None):
    """Isometric view from the south-east (sees south and east faces). Draws only exposed faces."""
    sub = w.v[x0:x1 + 1, :, z0:z1 + 1].copy()
    if ycut is not None:
        sub[:, ycut - w.ymin + 1:, :] = 0
    if ymin is not None:
        sub[:, :max(0, ymin - w.ymin), :] = 0
    W, H, L = sub.shape
    full = np.array([0] + [1 for b in w.pal[1:]], bool)
    transparent = np.array([("glass" in b or "water" in b or "pane" in b or "air" == b) for b in w.pal], bool)
    solid = full[sub] & ~transparent[sub]
    pad = np.zeros((W + 2, H + 2, L + 2), bool); pad[1:-1, 1:-1, 1:-1] = solid
    exp_top = ~pad[1:-1, 2:, 1:-1]; exp_e = ~pad[2:, 1:-1, 1:-1]; exp_s = ~pad[1:-1, 1:-1, 2:]
    vis = (sub != 0) & (exp_top | exp_e | exp_s | transparent[sub] | ~full[sub])
    xs, ys, zs = np.nonzero(vis)
    c30, s30 = 0.866 * S, 0.5 * S
    # view from south-east: screen x = (x - z), depth = x + z + y
    px = lambda x, y, z: ((x - z) * c30, (x + z) * s30 - y * S)
    allx = [px(0, 0, 0), px(W, 0, 0), px(0, 0, L), px(W, 0, L), px(0, H, 0), px(W, H, L)]
    mnx = min(p[0] for p in allx) - 10; mxx = max(p[0] for p in allx) + 10
    mny = min(p[1] for p in allx) - 50; mxy = max(p[1] for p in allx) + 10
    img = Image.new("RGB", (int(mxx - mnx), int(mxy - mny)), (196, 214, 230)); d = ImageDraw.Draw(img, "RGBA")
    order = np.argsort(xs + zs + ys, kind="stable")
    for i in order:
        x, y, z = int(xs[i]), int(ys[i]), int(zs[i])
        b = w.pal[sub[x, y, z]]; c = color(b)
        n = name(b)
        a = 150 if ("glass" in n or "water" in n) else 255
        m, h, y0 = 0.0, 1.0, 0.0
        if any(k in n for k in SMALL): m, h = 0.32, 0.6
        elif any(k in n for k in THIN): h = 0.12
        elif "slab" in n and "type=bottom" in b: h = 0.5
        elif "slab" in n and "type=top" in b: y0 = 0.5
        elif "trapdoor" in n and "open=false" in b: (y0, h) = (0.82, 1.0) if "half=top" in b else (0, 0.18)
        def P(xx, yy, zz):
            sx, sy = px(xx, yy, zz); return (sx - mnx, sy - mny)
        X0, X1, Z0, Z1, Y0, Y1 = x + m, x + 1 - m, z + m, z + 1 - m, y + y0, y + h
        sh = lambda f: (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)), a)
        ol = (0, 0, 0, 30)
        d.polygon([P(X0, Y0, Z1), P(X1, Y0, Z1), P(X1, Y1, Z1), P(X0, Y1, Z1)], fill=sh(0.72), outline=ol)  # south
        d.polygon([P(X1, Y0, Z0), P(X1, Y0, Z1), P(X1, Y1, Z1), P(X1, Y1, Z0)], fill=sh(0.86), outline=ol)  # east
        d.polygon([P(X0, Y1, Z0), P(X1, Y1, Z0), P(X1, Y1, Z1), P(X0, Y1, Z1)], fill=sh(1.0), outline=ol)   # top
    if title:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        d.text((10, 10), title, fill=(20, 20, 20), font=f)
    img.save(path)
