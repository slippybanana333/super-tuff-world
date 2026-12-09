/* 4-neighbour walk flood on a height grid: a step is allowed when |dh| <= 1.
   usage: flood heights.i16 W H seeds.i32 out.u8   (heights row-major [z][x]; seeds = pairs x,z) */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
int main(int c, char **v) {
  if (c < 6) return 2;
  long W = atol(v[2]), H = atol(v[3]), N = W * H;
  int16_t *h = malloc(N * 2); uint8_t *r = calloc(N, 1); int32_t *q = malloc(N * 4);
  FILE *f = fopen(v[1], "rb"); if (fread(h, 2, N, f) != (size_t)N) return 3; fclose(f);
  f = fopen(v[4], "rb"); long qh = 0, qt = 0; int32_t s[2];
  while (fread(s, 4, 2, f) == 2) { long i = (long)s[1] * W + s[0]; if (i >= 0 && i < N && !r[i]) { r[i] = 1; q[qt++] = i; } }
  fclose(f);
  while (qh < qt) {
    long i = q[qh++], x = i % W, z = i / W;
    long nb[4] = {x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, z > 0 ? i - W : -1, z < H - 1 ? i + W : -1};
    for (int k = 0; k < 4; k++) { long j = nb[k]; if (j < 0 || r[j]) continue;
      int d = h[j] - h[i]; if (d <= 1 && d >= -1) { r[j] = 1; q[qt++] = j; } }
  }
  f = fopen(v[5], "wb"); fwrite(r, 1, N, f); fclose(f);
  fprintf(stderr, "reached %ld of %ld\n", qt, N); return 0;
}
