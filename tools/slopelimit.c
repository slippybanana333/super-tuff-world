/* Carve a height grid so every floor cell is at most 1 above a floor neighbour reachable chain:
   h[i] = min(h[i], h[j] + 1) over 4-neighbours j that are floor (h < wall_min). Walls (h >= wall_min) untouched.
   Lowers only. usage: slopelimit heights.i16 W H wall_min   (in place) */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
int main(int c, char **v) {
  if (c < 5) return 2;
  long W = atol(v[2]), H = atol(v[3]), N = W * H; int wm = atoi(v[4]);
  int16_t *h = malloc(N * 2); FILE *f = fopen(v[1], "rb"); if (fread(h, 2, N, f) != (size_t)N) return 3; fclose(f);
  long changed = 1, total = 0; int it = 0;
  while (changed && it < 200) { changed = 0; it++;
    for (int pass = 0; pass < 2; pass++)
      for (long k = 0; k < N; k++) { long i = pass ? N - 1 - k : k; if (h[i] >= wm) continue;
        long x = i % W; long nb[4] = {x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, i >= W ? i - W : -1, i < N - W ? i + W : -1};
        for (int q = 0; q < 4; q++) { long j = nb[q]; if (j < 0 || h[j] >= wm) continue;
          if (h[i] > h[j] + 1) { total += h[i] - h[j] - 1; h[i] = h[j] + 1; changed++; } } }
  }
  f = fopen(v[1], "wb"); fwrite(h, 2, N, f); fclose(f);
  fprintf(stderr, "iterations %d, blocks carved %ld\n", it, total); return 0;
}
