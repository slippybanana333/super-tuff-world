"""Showcase renderer: orthographic voxel ray tracer (numpy) with sun shadows, Minecraft-style ambient occlusion,
per-texel noise, sky gradient and haze. render(w, view, path) - see VIEWS at the bottom."""
import math, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, "/home/user/mesa-town")
from mc import name
import render as Rn

SKIP = ("torch", "sign", "button", "lever", "poppy", "dandelion", "cornflower", "allium", "tulip", "daisy", "bluet", "orchid",
        "short_grass", "fern", "dead_bush", "carpet", "pressure_plate", "rail", "redstone_wire", "ladder", "chain", "banner",
        "glass_pane", "tripwire", "item_frame", "frame", "repeater", "comparator", "candle", "lily_of", "hanging_roots", "light")
EMIT = ("lantern", "froglight", "campfire", "glowstone", "shroomlight", "sea_lantern", "lava", "magma")

def _tables(w):
    pal = w.pal
    occ = np.zeros(len(pal), bool); col = np.zeros((len(pal), 3), np.float32)
    water = np.zeros(len(pal), bool); glass = np.zeros(len(pal), bool); emit = np.zeros(len(pal), bool)
    for i, b in enumerate(pal):
        n = name(b)
        if n in ("air", "cave_air", "void_air"):
            continue
        col[i] = Rn.color(b)
        if col[i].tolist() == [255, 0, 255]:
            col[i] = (150, 120, 100)
        water[i] = n == "water" or n in ("kelp", "seagrass")
        glass[i] = "glass" in n
        emit[i] = any(k in n for k in EMIT)
        occ[i] = not any(k in n for k in SKIP)
    return occ, col / 255.0, water, glass, emit

def render(w, path, x0, z0, x1, z1, az=45.0, el=32.0, width=1600, height=1000, zoom=None, ycut=None, ymin=None,
           title=None, sub=None, ss=1.5, sun=(-0.45, 0.80, 0.40), haze=0.25, marks=()):
    t0 = time.time()
    occ_t, col_t, water_t, glass_t, emit_t = _tables(w)
    V = w.v[x0:x1 + 1, :, z0:z1 + 1]
    if ycut is not None:
        V = V.copy(); V[:, ycut - w.ymin + 1:, :] = 0
    if ymin is not None:
        V = V.copy() if ycut is None else V; V[:, :max(0, ymin - w.ymin), :] = 0
    occ = occ_t[V]
    # trim empty top
    ys = np.nonzero(occ.any(axis=(0, 2)))[0]
    GH = min(int(ys.max()) + 2, V.shape[1]) if len(ys) else V.shape[1]
    occ = occ[:, :GH, :]; V = V[:, :GH, :]
    GX, _, GZ = occ.shape
    W2, H2 = int(width * ss), int(height * ss)
    a, e = math.radians(az), math.radians(el)
    d = np.array([-math.cos(e) * math.sin(a), -math.sin(e), -math.cos(e) * math.cos(a)])     # view direction
    r = np.cross(d, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, d)
    YL = int(ys.min()) if len(ys) else 0       # lowest occupied layer (ignore emptied bottom)
    centre = np.array([GX / 2, YL + (GH - YL) * 0.35, GZ / 2])
    if zoom is None:                         # fit the box
        pts = np.array([[x, y, z] for x in (0, GX) for y in (YL, GH) for z in (0, GZ)]) - centre
        pr, pu = pts @ r, pts @ u
        zoom = max((pr.max() - pr.min()) / W2, (pu.max() - pu.min()) / H2) * 1.04
        centre = centre + r * (pr.max() + pr.min()) / 2 + u * (pu.max() + pu.min()) / 2
    else:
        zoom /= ss
    jj, ii = np.mgrid[0:H2, 0:W2]
    O = centre + ((ii - W2 / 2) * zoom)[..., None] * r - ((jj - H2 / 2) * zoom)[..., None] * u - d * 2000
    O = O.reshape(-1, 3); N = len(O)
    # slab entry
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    lo, hi = np.zeros(3), np.array([GX, GH, GZ], float)
    t1, t2 = (lo - O) * inv, (hi - O) * inv
    tn, tf = np.minimum(t1, t2).max(1), np.maximum(t1, t2).min(1)
    hitbox = tf > np.maximum(tn, 0)

    def march(O, dvec, tstart, idx, maxit=4000, want_any=False):
        """DDA for parallel rays. returns (hit mask, t, cell(3), axis)."""
        n = len(idx)
        inv = 1.0 / np.where(np.abs(dvec) < 1e-9, 1e-9, dvec)
        step = np.sign(dvec).astype(np.int64); step[step == 0] = 1
        tdel = np.abs(inv)
        P = O[idx] + dvec * (tstart[idx] + 1e-4)[:, None]
        cell = np.floor(P).astype(np.int64)
        cell[:, 0] = np.clip(cell[:, 0], 0, GX - 1); cell[:, 1] = np.clip(cell[:, 1], 0, GH - 1); cell[:, 2] = np.clip(cell[:, 2], 0, GZ - 1)
        nxt = cell + (step > 0)
        tmax = (nxt - O[idx]) * inv
        tmax = np.where(np.abs(dvec) < 1e-9, 1e30, tmax)
        act = np.arange(n)
        hit = np.zeros(n, bool); th = np.zeros(n); ch = np.zeros((n, 3), np.int64); axh = np.zeros(n, np.int64)
        axis = np.full(n, 1)
        for it in range(maxit):
            if len(act) == 0:
                break
            c = cell[act]
            inside = (c[:, 0] >= 0) & (c[:, 0] < GX) & (c[:, 1] >= 0) & (c[:, 1] < GH) & (c[:, 2] >= 0) & (c[:, 2] < GZ)
            act = act[inside]; c = c[inside]
            if len(act) == 0:
                break
            o = occ[c[:, 0], c[:, 1], c[:, 2]]
            if o.any():
                h = act[o]
                hit[h] = True; ch[h] = c[o]; axh[h] = axis[h]
                k = axis[h]
                th[h] = tmax[h, k] - tdel[k]
                act = act[~o]
            tm = tmax[act]
            k = np.argmin(tm, axis=1)
            axis[act] = k
            cell[act, k] += step[k]
            tmax[act, k] += tdel[k]
        return hit, th, ch, axh

    idx = np.nonzero(hitbox)[0]
    tstart = np.maximum(tn, 0)
    hit, th, ch, axh = march(O, d, tstart, idx)
    hidx = idx[hit]; ch = ch[hit]; axh = axh[hit]; th = th[hit]
    t_hit = np.maximum(th, tstart[hidx])
    P = O[hidx] + d * t_hit[:, None]
    step = np.sign(d).astype(np.int64)
    nrm = np.zeros((len(hidx), 3), np.int64); nrm[np.arange(len(hidx)), axh] = -step[axh]
    # if the ray started inside a block (cut planes), make it a top face
    bid = V[ch[:, 0], ch[:, 1], ch[:, 2]]
    base = col_t[bid].copy()
    # tangent coords for AO + texture
    ta = np.where(axh[:, None] == 0, [0, 0, 1], np.where(axh[:, None] == 1, [1, 0, 0], [1, 0, 0]))
    tb = np.where(axh[:, None] == 0, [0, 1, 0], np.where(axh[:, None] == 1, [0, 0, 1], [0, 1, 0]))
    fr = P - ch
    uu = np.clip((fr * ta).sum(1), 0, 0.999); vv = np.clip((fr * tb).sum(1), 0, 0.999)
    def O_(c):
        ok = (c[:, 0] >= 0) & (c[:, 0] < GX) & (c[:, 1] >= 0) & (c[:, 1] < GH) & (c[:, 2] >= 0) & (c[:, 2] < GZ)
        out = np.zeros(len(c), np.float32)
        cc = c[ok]; out[ok] = occ[cc[:, 0], cc[:, 1], cc[:, 2]]
        return out
    f = ch + nrm
    sa_m, sa_p, sb_m, sb_p = O_(f - ta), O_(f + ta), O_(f - tb), O_(f + tb)
    corner = {(sa, sb): O_(f + sa * ta + sb * tb) for sa in (-1, 1) for sb in (-1, 1)}
    def cao(sa, sb):
        s1 = sa_m if sa < 0 else sa_p; s2 = sb_m if sb < 0 else sb_p
        o = np.where((s1 > 0) & (s2 > 0), 3, s1 + s2 + corner[(sa, sb)])
        return 1 - 0.17 * o
    ao = (cao(-1, -1) * (1 - uu) * (1 - vv) + cao(1, -1) * uu * (1 - vv) + cao(-1, 1) * (1 - uu) * vv + cao(1, 1) * uu * vv)
    # texture noise (16x16 texels)
    tu, tv = (uu * 16).astype(np.int64), (vv * 16).astype(np.int64)
    hsh = (ch[:, 0] * 73856093) ^ (ch[:, 1] * 19349663) ^ (ch[:, 2] * 83492791) ^ (tu * 2654435761) ^ (tv * 40503) ^ (axh * 977)
    nz = ((hsh % 1000) / 1000.0 - 0.5) * 0.16
    blk = (((ch[:, 0] * 31 + ch[:, 1] * 17 + ch[:, 2] * 7) % 100) / 100.0 - 0.5) * 0.08
    base *= (1 + nz + blk)[:, None]
    # sun
    L = np.array(sun, float); L /= np.linalg.norm(L)
    lam = np.clip((nrm * L).sum(1), 0, 1)
    so = P + nrm * 0.02
    shadow_hit, _, _, _ = march(so, L, np.zeros(len(so)), np.arange(len(so)), maxit=900)
    sunlit = lam * (~shadow_hit)
    sky = 0.42 + 0.18 * (nrm[:, 1] > 0) + 0.06 * (nrm[:, 1] == 0)
    light = sky * ao + 0.78 * sunlit * (0.6 + 0.4 * ao)
    rgb = base * light[:, None] * np.array([1.04, 1.0, 0.94])          # warm sun
    wt = water_t[bid]
    if wt.any():
        rgb[wt] = rgb[wt] * 0.55 + np.array([0.33, 0.55, 0.78]) * 0.45 + 0.12 * (nrm[wt, 1:2] > 0)
    em = emit_t[bid]
    rgb[em] = np.maximum(rgb[em], base[em] * 1.15)
    # haze by depth
    tt = t_hit - t_hit.min(); tt = tt / max(tt.max(), 1)
    hz = np.array([0.80, 0.84, 0.90])
    rgb = rgb * (1 - haze * tt[:, None] ** 1.5) + hz * haze * tt[:, None] ** 1.5
    # compose
    img = np.zeros((N, 3), np.float32)
    jy = (np.arange(N) // W2) / H2
    top, bot = np.array([0.42, 0.62, 0.88]), np.array([0.86, 0.90, 0.95])
    img[:] = top * (1 - jy[:, None]) + bot * jy[:, None]
    img[hidx] = rgb
    img = np.clip(img, 0, 1).reshape(H2, W2, 3)
    # gentle tone curve
    img = img ** 0.92
    im = Image.fromarray((img * 255).astype(np.uint8))
    if ss != 1:
        im = im.resize((width, height), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=40, threshold=2))
    if marks:                                 # (x, y, z, label) world points -> pin + label
        dr = ImageDraw.Draw(im, "RGBA")
        fm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
        for (mx, my, mz, lab) in marks:
            pp = np.array([mx - x0 + 0.5, my - w.ymin + 0.5, mz - z0 + 0.5]) - centre
            sx = ((pp @ r) / zoom + W2 / 2) * width / W2; sy = (-(pp @ u) / zoom + H2 / 2) * height / H2
            ty = sy - 46
            dr.line((sx, sy, sx, ty), fill=(20, 15, 10, 230), width=2)
            dr.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=(255, 220, 80, 255), outline=(20, 15, 10, 255))
            tw = dr.textlength(lab, font=fm)
            dr.rounded_rectangle((sx - tw / 2 - 8, ty - 26, sx + tw / 2 + 8, ty), 7, fill=(15, 12, 10, 200))
            dr.text((sx - tw / 2, ty - 23), lab, fill=(255, 236, 205), font=fm)
    if title:
        dr = ImageDraw.Draw(im, "RGBA")
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
        tw = max(dr.textlength(title, font=fb), dr.textlength(sub or "", font=fs))
        dr.rounded_rectangle((18, 18, 18 + tw + 32, 18 + (82 if sub else 56)), 12, fill=(15, 12, 10, 170))
        dr.text((34, 26), title, fill=(255, 236, 205), font=fb)
        if sub:
            dr.text((34, 66), sub, fill=(225, 215, 200), font=fs)
    im.save(path)
    print(f"{path.split('/')[-1]}: {len(hidx)} hits, {time.time() - t0:.0f}s")
