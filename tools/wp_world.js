// Super Tuff World terrain: WorldPainter headless.  wpscript tools/wp_world.js <config.json>
// Needs tools/wphelper/classes on wpscript's classpath (tools/setup.sh adds "-classpath/a" to wpscript.vmoptions).
// config: {height(png), biome_raw, zone_raw, w, h, out, name, shift:[x,z], water, platform,
//          biomes:[{wp_id, terrain, frost, tree:[layer,level]|null}], caves:{Caves:n,...}, resources:n}
var Files = java.nio.file.Files, Paths = java.nio.file.Paths;
var C = JSON.parse(new java.lang.String(Files.readAllBytes(Paths.get(arguments[0])), "UTF-8"));
var t0 = java.lang.System.currentTimeMillis();
function log(s) { print(((java.lang.System.currentTimeMillis() - t0) / 1000).toFixed(1) + "s " + s); }
var PM = Packages.org.pepsoft.worldpainter.plugins.PlatformManager.getInstance();
var all = PM.getAllPlatforms(), P = null;
for (var i = 0; i < all.size(); i++) if (all.get(i).id == C.platform) P = all.get(i);
var hm = wp.getHeightMap().fromFile(C.height).go(); log("height loaded");
var world = wp.createWorld().fromHeightMap(hm).withMapFormat(P).withLowerBuildLimit(-64).withUpperBuildLimit(320)
    .fromLevels(0, 65535).toLevels(-64, 65471).shift(C.shift[0], C.shift[1]).withWaterLevel(C.water).go();
hm = null; log("world created");
var T = Java.type("org.pepsoft.worldpainter.Terrain"), L = Java.type("org.pepsoft.worldpainter.layers.Layer");
function layer(n) { return wp.getLayer().withName(n).go(); }
var n = C.biomes.length;
var ids = Java.to(C.biomes.map(function (b) { return b.wp_id; }), "int[]");
var ter = Java.to(C.biomes.map(function (b) { return T.valueOf(b.terrain); }), "org.pepsoft.worldpainter.Terrain[]");
var fro = Java.to(C.biomes.map(function (b) { return !!b.frost; }), "boolean[]");
var tl = Java.to(C.biomes.map(function (b) { return b.tree ? layer(b.tree[0]) : null; }), "org.pepsoft.worldpainter.layers.Layer[]");
var tv = Java.to(C.biomes.map(function (b) { return b.tree ? b.tree[1] : 0; }), "int[]");
var cn = Object.keys(C.caves);
var cl = Java.to(cn.map(function (k) { return layer(k); }), "org.pepsoft.worldpainter.layers.Layer[]");
var cv = Java.to(cn.map(function (k) { return C.caves[k]; }), "int[]");
var Paint = Java.type("stw.Paint");
log(Paint.paint(world, C.biome_raw, C.zone_raw, C.w, C.h, C.shift[0], C.shift[1], ids, ter, fro, tl, tv, cl, cv, layer("Resources"), C.resources));
var rt = java.lang.Runtime.getRuntime(); log("heap MB " + Math.round((rt.totalMemory() - rt.freeMemory()) / 1048576));
world.setName(C.name);
// Export in bands of region rows (resumable: a band with a DONE marker is skipped). Each band goes to <out>/band_NN.
var Point = java.awt.Point, HashSet = java.util.HashSet, WES = Java.type("org.pepsoft.worldpainter.exporting.WorldExportSettings");
var Step = Java.type("org.pepsoft.worldpainter.exporting.WorldExportSettings$Step");
var dim = world.getDimension(Packages.org.pepsoft.worldpainter.Dimension.Anchor.NORMAL_DETAIL);
var rows = C.band_rows || 4;                                     // region rows per band (1 region = 4 x 4 tiles)
var tz0 = Math.floor(C.shift[1] / 128), tz1 = Math.floor((C.shift[1] + C.h - 1) / 128);
var rz0 = Math.floor(tz0 / 4), rz1 = Math.floor(tz1 / 4);
function rmrf(f) { var k = f.listFiles(); if (k) for (var i = 0; i < k.length; i++) rmrf(k[i]); f["delete"](); }
var band = 0;
for (var rz = rz0; rz <= rz1; rz += rows, band++) {
  var name = "band_" + (band < 10 ? "0" : "") + band, dir = C.out + "/" + name;
  if (Files.exists(Paths.get(dir + "/DONE"))) { log(name + " already done"); continue; }
  if (Files.exists(Paths.get(dir))) rmrf(new java.io.File(dir));
  Files.createDirectories(Paths.get(dir));
  var tiles = new HashSet();
  var it = dim.getTiles().iterator();
  while (it.hasNext()) { var t = it.next(); var r = Math.floor(t.getY() / 4); if (r >= rz && r < rz + rows) tiles.add(new Point(t.getX(), t.getY())); }
  world.setExportSettings(new WES(java.util.Collections.singleton(0), tiles, java.util.EnumSet.noneOf(Step.class)));
  wp.exportWorld(world).toDirectory(dir).go();
  Files.write(Paths.get(dir + "/DONE"), new java.lang.String("ok").getBytes());
  log(name + " exported (" + tiles.size() + " tiles, region rows " + rz + ".." + (rz + rows - 1) + ")");
}
log("all bands exported");
