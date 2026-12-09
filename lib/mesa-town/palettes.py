from PIL import Image, ImageDraw, ImageFont
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf"
big, mid, small = (ImageFont.truetype(F % "-Bold", 26), ImageFont.truetype(F % "-Bold", 17), ImageFont.truetype(F % "", 13))
P = [
 ("1  Wild West Frontier", "saloon, sheriff, bank, general store, train depot", [
   ("Walls", "spruce + dark oak planks", (100, 74, 44)), ("Frames", "stripped dark oak logs", (72, 52, 34)),
   ("Base", "red sandstone + cobble", (176, 90, 40)), ("Fronts", "acacia planks (painted look)", (168, 90, 50)),
   ("Roofs", "dark oak + spruce stairs", (66, 43, 20)), ("Streets", "coarse dirt + red sand", (160, 85, 45)),
   ("Accent", "barrels, hay, lanterns", (200, 170, 40)), ("Glass", "brown stained panes", (110, 80, 50))]),
 ("2  Adobe Pueblo", "stacked terraced homes, wooden beams poking out", [
   ("Walls", "mud bricks + packed mud", (140, 106, 80)), ("Plaster", "white / orange terracotta", (210, 178, 160)),
   ("Base", "smooth red sandstone", (186, 99, 50)), ("Beams", "stripped acacia logs", (174, 92, 59)),
   ("Roofs", "flat mud brick + slabs", (130, 98, 72)), ("Ladders", "bamboo + acacia", (190, 160, 80)),
   ("Accent", "decorated pots, flower pots", (160, 80, 50)), ("Glass", "none / trapdoor shutters", (150, 90, 60))]),
 ("3  Desert Kingdom", "domes, arches, towers, a bazaar under awnings", [
   ("Walls", "smooth + cut sandstone", (216, 202, 155)), ("Trim", "cut red sandstone", (186, 99, 50)),
   ("Base", "white terracotta", (210, 178, 160)), ("Tiles", "cyan + blue glazed terracotta", (40, 120, 140)),
   ("Domes", "oxidized copper / gold", (82, 162, 132)), ("Wood", "dark oak lattices", (66, 43, 20)),
   ("Fabric", "red + orange wool awnings", (180, 50, 40)), ("Accent", "gold blocks, lanterns", (240, 200, 50))]),
 ("4  Canyon Cliff City", "homes carved into mesa cliffs, rope bridges", [
   ("Walls", "terracotta bands (natural)", (161, 83, 37)), ("Carved", "red sandstone + chiseled", (176, 90, 40)),
   ("Floors", "acacia planks", (168, 90, 50)), ("Frames", "jungle logs", (85, 68, 25)),
   ("Bridges", "acacia slabs + chains", (130, 130, 140)), ("Roofs", "brown terracotta + acacia", (77, 51, 36)),
   ("Accent", "scaffolding, lanterns", (200, 170, 100)), ("Plants", "dead bush, cactus", (90, 130, 50))]),
 ("5  Gold Rush Boomtown", "mine entrances, rails, smelter, ore carts", [
   ("Walls", "spruce + birch planks", (115, 85, 49)), ("Industry", "cobbled deepslate", (77, 77, 80)),
   ("Base", "red sandstone", (176, 90, 40)), ("Metal", "iron blocks + copper", (200, 200, 205)),
   ("Roofs", "weathered copper / spruce", (100, 150, 110)), ("Rails", "rails + powered rails", (140, 110, 80)),
   ("Accent", "gold, blast furnaces", (240, 200, 50)), ("Smoke", "campfires, chains", (230, 140, 40))]),
]
SW, RH = 128, 150
W = 40 + SW * 8 + 7 * 8; H = 40 + RH * len(P)
img = Image.new("RGB", (W, H), (34, 28, 26)); d = ImageDraw.Draw(img)
for i, (name, desc, sw) in enumerate(P):
    y = 20 + i * RH
    d.text((20, y), name, fill=(255, 255, 255), font=big)
    d.text((20 + d.textlength(name, font=big) + 16, y + 8), desc, fill=(200, 190, 180), font=small)
    for j, (role, block, c) in enumerate(sw):
        x = 20 + j * (SW + 8); yy = y + 40
        d.rounded_rectangle((x, yy, x + SW, yy + 60), 6, fill=c, outline=(0, 0, 0))
        d.text((x, yy + 64), role, fill=(255, 255, 255), font=mid)
        line, ly = "", yy + 84
        for w in block.split():
            if d.textlength(line + " " + w, font=small) > SW and line:
                d.text((x, ly), line, fill=(205, 200, 195), font=small); ly += 15; line = w
            else:
                line = (line + " " + w).strip()
        d.text((x, ly), line, fill=(205, 200, 195), font=small)
img.save("palettes.png")
