package stw;

import java.io.RandomAccessFile;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import org.pepsoft.worldpainter.*;
import org.pepsoft.worldpainter.layers.*;

/** Per-pixel painting for Super Tuff World (WorldPainter's MappingOp keeps only one level mapping per op).
 *  biome/zone: raw uint8 files, row-major [z][x], size w*h, pixel (0,0) = world (shiftX, shiftZ).
 *  Per biome index i: biomeId[i], terrain[i], frost[i], treeLayer[i] (null = none) at treeLevel[i].
 *  Zone 0: caveLayers at caveLevels + trees; zone 1 (protected): no caves, no trees, no water. Resources (ores + water/lava pockets) outside protected zones. */
public class Paint {
    public static String paint(World2 world, String biomeRaw, String zoneRaw, int w, int h, int shiftX, int shiftZ,
                               int[] biomeId, Terrain[] terrain, boolean[] frost, Layer[] treeLayer, int[] treeLevel,
                               Layer[] caveLayers, int[] caveLevels, Layer resources, int resLevel) throws Exception {
        Dimension dim = world.getDimension(Dimension.Anchor.NORMAL_DETAIL);
        Layer biomeL = Biome.INSTANCE, frostL = Frost.INSTANCE;
        MappedByteBuffer B, Z;
        try (RandomAccessFile fb = new RandomAccessFile(biomeRaw, "r"); RandomAccessFile fz = new RandomAccessFile(zoneRaw, "r")) {
            B = fb.getChannel().map(FileChannel.MapMode.READ_ONLY, 0, (long) w * h);
            Z = fz.getChannel().map(FileChannel.MapMode.READ_ONLY, 0, (long) w * h);
        }
        dim.setEventsInhibited(true);
        long n = 0, outside = 0; int tiles = 0;
        for (Tile t : dim.getTiles()) {
            tiles++;
            int bx = t.getX() * 128, bz = t.getY() * 128;
            for (int lz = 0; lz < 128; lz++) for (int lx = 0; lx < 128; lx++) {
                int px = bx + lx - shiftX, pz = bz + lz - shiftZ;
                if (px < 0 || pz < 0 || px >= w || pz >= h) { outside++; continue; }
                long k = (long) pz * w + px;
                int b = B.get((int) k) & 0xff, z = Z.get((int) k) & 0xff;
                if (b >= biomeId.length) b = 0;
                t.setLayerValue(biomeL, lx, lz, biomeId[b]);
                t.setTerrain(lx, lz, terrain[b]);
                if (frost[b]) t.setBitLayerValue(frostL, lx, lz, true);
                if (z == 0) {
                    if (treeLayer[b] != null) t.setLayerValue(treeLayer[b], lx, lz, treeLevel[b]);
                    for (int c = 0; c < caveLayers.length; c++) t.setLayerValue(caveLayers[c], lx, lz, caveLevels[c]);
                } else {
                    t.setWaterLevel(lx, lz, dim.getMinHeight());   // protected zones (spawn, city, maze sinkhole): no WP water
                }
                if (resources != null && z == 0) t.setLayerValue(resources, lx, lz, resLevel);   // no water/lava pockets in protected zones
                n++;
            }
        }
        dim.setEventsInhibited(false);
        return "painted " + n + " columns in " + tiles + " tiles (" + outside + " outside the maps)";
    }
}
