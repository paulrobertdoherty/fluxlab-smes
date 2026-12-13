#include <cmath>
#include <vector>

// Approximate Neumann integral and fields, for shortlisting only. Each
// input element contains the midpoint and directed length of one segment.
// All four subfilaments in each pack have identical numerical core radii.
extern "C" double fields(int n, const double *geom, double core, double *out) {
    std::vector<float> buf(n * 12);
    float *x = buf.data(), *y = x + n * 2, *z = y + n * 2;
    float *u = z + n * 2, *v = u + n * 2, *w = v + n * 2;
    for (int j = 0; j < 2 * n; j++) {
        const double *p = geom + 6 * (j / 2);
        const double q = (j % 2 ? 1 : -1) / sqrt(12.);
        x[j] = p[0] + q * p[3];
        y[j] = p[1] + q * p[4];
        z[j] = p[2] + q * p[5];
        u[j] = p[3] * .5;
        v[j] = p[4] * .5;
        w[j] = p[5] * .5;
    }
    double energy = 0;
    for (int i = 0; i < n; i++) {
        const double *p = geom + 6 * i;
        // Sample two Gauss points for forces and the midpoint for peak field.
        for (int l = 0; l < 3; l++) {
            float a = l == 2 ? p[0] : x[i * 2 + l];
            float b = l == 2 ? p[1] : y[i * 2 + l];
            float c = l == 2 ? p[2] : z[i * 2 + l];
            float h = core * core, fx = 0, fy = 0, fz = 0, e = 0;
            float tx = u[2 * i], ty = v[2 * i], tz = w[2 * i];
            #pragma omp simd reduction(+:fx,fy,fz,e)
            for (int j = 0; j < 2 * n; j++) {
                float dx = a - x[j], dy = b - y[j], dz = c - z[j];
                float inv = 1.f / sqrtf(dx * dx + dy * dy + dz * dz + h);
                float inv3 = inv * inv * inv;
                e += (u[j] * tx + v[j] * ty + w[j] * tz) * inv;
                fx += (v[j] * dz - w[j] * dy) * inv3;
                fy += (w[j] * dx - u[j] * dz) * inv3;
                fz += (u[j] * dy - v[j] * dx) * inv3;
            }
            if (l != 2) energy += e;
            out[9 * i + 3 * l] = fx;
            out[9 * i + 3 * l + 1] = fy;
            out[9 * i + 3 * l + 2] = fz;
        }
    }
    return energy;
}
