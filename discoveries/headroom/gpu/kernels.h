#pragma once

// All arrays are contiguous row-major host doubles. Calls finish synchronously.
// Return zero on success, otherwise use gpu_error() on the calling thread.
// To select a device set CUDA_VISIBLE_DEVICES before launching the process.
#ifdef __cplusplus
extern "C" {
#endif
const char *gpu_error(void);
int gpu_info(char *buf, int capacity);

// geom[n][6] = midpoint, dl. out[n][9] = B at the two Gauss points
// and the midpoint, in the same units as independent_supports/fields.cpp.
int gpu_screen(int n, const double *geom, double core, double *out, double *energy);

// segments[n][14] = midpoint[3], direction[3], length, core, turns, amp,
//                   zero-based coil index, dl[3]. matrix[bundles][bundles].
int gpu_matrix(int n, const double *segments, int bundles, double *matrix);

// points[m][4] = position[3], receiver core (0 for a field probe).
// out[m][3] = B in tesla.
int gpu_fields(int n, const double *segments, int m, const double *points, double *out);

// samples[m][8] = position[3], receiver core, dl[3], weighted current.
// Return I dl × B at Gauss points, B itself for midpoint probes (core = 0).
int gpu_loads(int n, const double *segments, int m, const double *samples, double *out);

// frames[n][15] = origin[3], three consecutive axes[3][3], scales[3].
// Uses the same points as gpu_fields. out[m] = mean mixture density.
int gpu_pdf(int n, const double *frames, int m, const double *points, double *out);
#ifdef __cplusplus
}
#endif
