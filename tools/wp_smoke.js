// Smoke test: heightmap PNG -> 1.21.11 world. Usage: wpscript tools/wp_smoke.js <heightmap.png> <out_dir>
var PM = Packages.org.pepsoft.worldpainter.plugins.PlatformManager.getInstance();
var hm = wp.getHeightMap().fromFile(arguments[0]).go();
var world = wp.createWorld().fromHeightMap(hm).fromLevels(0, 255).toLevels(0, 255).go();
var all = PM.getAllPlatforms(), P = null;
for (var i = 0; i < all.size(); i++) if (all.get(i).id == "org.pepsoft.anvil.1.21.11") P = all.get(i);
world.setPlatform(P); world.setMinHeight(-64); world.setMaxHeight(320);
print("platform: " + world.getPlatform().displayName + " heights " + world.getMinHeight() + ".." + world.getMaxHeight());
world.setName("wptest");
wp.exportWorld(world).toDirectory(arguments[1]).go();
print("exported");
