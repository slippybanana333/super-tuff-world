#include "cubiomes/generator.h"
#include <stdio.h>
#include <stdlib.h>
/* Vanilla climate temperature for the world seed, used by design/ocean_ring.py to pick ocean biome variants
   (frozen / cold / ocean / lukewarm / warm) that match the land next to them, like vanilla does.
   Needs cubiomes (github.com/Cubitect/cubiomes, MIT): gcc -O2 ocean_temp.c cubiomes/libcubiomes.a -lm -o ocean_temp
   ./ocean_temp -5411648336924710390 temp.raw   -> int16 temperature x10000 on a 16-block grid, x/z -10000..9999.
   Then: class = digitize(t, [-4500, -1500, 2000, 5500]) -> design/data/ocean_temp.png (vanilla's ocean thresholds).
   Checked against the generated world: 105/105 vanilla ocean samples agree. */
int main(int c,char**v){uint64_t seed=strtoll(v[1],0,10);
 Generator g;setupGenerator(&g,MC_1_21_WD,0);applySeed(&g,DIM_OVERWORLD,seed);
 int N=1250;short*o=malloc(N*N*2);
 for(int j=0;j<N;j++)for(int i=0;i<N;i++){int64_t np[6];int x=-10000+i*16+8,z=-10000+j*16+8;
  sampleBiomeNoise(&g.bn,np,x>>2,16,z>>2,NULL,SAMPLE_NO_BIOME);o[j*N+i]=(short)np[0];}
 FILE*f=fopen(v[2],"wb");fwrite(o,2,N*N,f);fclose(f);}
