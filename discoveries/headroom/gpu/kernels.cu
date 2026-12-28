// Research backend for the continuous toroid. nvcc builds the CUDA path,
// g++ -x c++ builds a separately labelled CPU mirror of the same arithmetic.
// Keep FP64 division and square root rounding. Do not enable fast math.
#include "kernels.h"
#include <algorithm>
#include <climits>
#include <cmath>
#include <cstdio>
#include <stdexcept>
#include <vector>

#ifdef __CUDACC__
#include <cuda_runtime.h>
#define HD __host__ __device__ inline
#else
#define HD inline
#endif

namespace {
using std::size_t;
thread_local char diagnostic[512];

void require(bool valid, const char *why) {
    if (!valid) throw std::invalid_argument(why);
}

void finite_array(const double *data, size_t size) {
    for (size_t i = 0; i < size; ++i)
        require(std::isfinite(data[i]), "non-finite electromagnetic value");
}

// Never propagate an allocation or CUDA exception across the C ABI.
template<class F> int checked(F run) {
    diagnostic[0] = 0;
    try {
        run();
        return 0;
    } catch (const std::exception &e) {
        std::snprintf(diagnostic, sizeof diagnostic, "%s", e.what());
    } catch (...) {
        std::snprintf(diagnostic, sizeof diagnostic, "unknown native failure");
    }
    return 1;
}

constexpr int warp = 32;
#ifdef __CUDACC__
constexpr int threads = 128;

void cuda_check(cudaError_t status) {
    if (status != cudaSuccess) throw std::runtime_error(cudaGetErrorString(status));
}

template<class T> struct Buffer {
    T *ptr = nullptr;
    size_t bytes;
    explicit Buffer(size_t count) : bytes(count * sizeof(T)) {
        cuda_check(cudaMalloc(reinterpret_cast<void **>(&ptr), bytes));
    }
    Buffer(const T *data, size_t count) : Buffer(count) {
        cuda_check(cudaMemcpy(ptr, data, bytes, cudaMemcpyHostToDevice));
    }
    Buffer(const Buffer &) = delete;
    Buffer &operator=(const Buffer &) = delete;
    ~Buffer() { cudaFree(ptr); }
    // The blocking copy also checks completion of the preceding kernel.
    void read(T *data) const {
        cuda_check(cudaMemcpy(data, ptr, bytes, cudaMemcpyDeviceToHost));
    }
};

__device__ double warp_sum(double x) {
    for (int shift = warp / 2; shift; shift /= 2)
        x += __shfl_down_sync(0xffffffffu, x, shift);
    return x;
}
#endif

struct V { double x, y, z; };
HD V vec(const double *p) { return {p[0], p[1], p[2]}; }
HD V operator+(V a, V b) { return {a.x+b.x, a.y+b.y, a.z+b.z}; }
HD V operator-(V a, V b) { return {a.x-b.x, a.y-b.y, a.z-b.z}; }
HD V operator*(V a, double f) { return {a.x*f, a.y*f, a.z*f}; }
HD double dot(V a, V b) { return a.x*b.x + a.y*b.y + a.z*b.z; }
HD V cross(V a, V b) {
    return {a.y*b.z - a.z*b.y, a.z*b.x - a.x*b.z, a.x*b.y - a.y*b.x};
}
HD double norm(V a) { return sqrt(dot(a, a)); }
HD void store(double *dst, V a) { dst[0] = a.x; dst[1] = a.y; dst[2] = a.z; }

// Two-point quadrature from independent_supports/fields.cpp. One warp per
// receiving point, with the source coordinates in adjacent lanes contiguous.
HD V source(const double *p, size_t j, size_t count) {
    return {p[j], p[count + j], p[2*count + j]};
}

struct ScreenSum {
    V field{};
    double energy = 0;

    HD void add(const double *sources, size_t j, size_t count, V point,
                V tangent, double core2, bool gauss) {
        const V d = point - source(sources, j, count);
        const V dl = source(sources + 3*count, j, count);
        const double inv = 1.0 / sqrt(dot(d, d) + core2);
        field = field + cross(dl, d) * (inv * inv * inv);
        if (gauss) energy += dot(dl, tangent) * inv;
    }
};

HD void screen_point(int target, const double *geom, const double *sources,
                     size_t count, double core2, double *out, double *energies) {
    const size_t i = target / 3;
    const int k = target % 3;
    const V point = k == 2 ? vec(geom + 6*i) : source(sources, 2*i+k, count);
    const V tangent = vec(geom + 6*i+3) * 0.5;
#ifdef __CUDA_ARCH__
    const int lane = threadIdx.x % warp;
    ScreenSum sum;
    for (size_t j = lane; j < count; j += warp)
        sum.add(sources, j, count, point, tangent, core2, k != 2);
    sum.field = {warp_sum(sum.field.x), warp_sum(sum.field.y), warp_sum(sum.field.z)};
    sum.energy = warp_sum(sum.energy);
    if (lane != 0) return;
#else
    // Tiny roundoff can switch a discrete attachment tripod. Keep the same
    // lane assignments and reduction tree as CUDA, including partial warps.
    ScreenSum lanes[warp]{};
    for (size_t j = 0; j < count; ++j)
        lanes[j % warp].add(sources, j, count, point, tangent, core2, k != 2);
    for (int shift = warp / 2; shift; shift /= 2) {
        for (int lane = 0; lane < shift; ++lane) {
            lanes[lane].field = lanes[lane].field + lanes[lane + shift].field;
            lanes[lane].energy += lanes[lane + shift].energy;
        }
    }
    const ScreenSum &sum = lanes[0];
#endif
    store(out + 3ULL * target, sum.field);
    energies[target] = sum.energy;
}

#ifdef __CUDACC__
__global__ void screen_kernel(int n, const double *geom, const double *sources,
                              double core2, double *out, double *energies) {
    const unsigned target = blockIdx.x * (threads / warp) + threadIdx.x / warp;
    if (target < 3u * n)
        screen_point(target, geom, sources, 2ULL*n, core2, out, energies);
}
#endif

// src/em.rs field_with_core and tube_field_energy. Both reductions preserve
// the source order. This matters when a small net force selects a truss bar.
struct Field {
    static constexpr int width = 14;
    static constexpr int inputs = 4;
    static constexpr int outputs = 3;
    V value{};
    HD void add(const double *point, const double *s) {
        const V d = vec(point) - vec(s);
        const V u = vec(s+3);
        const double z = dot(u, d);
        const V perp = d - u * z;
        const double core2 = s[7] * s[7];
        const double h2 = dot(perp, perp) +
            (point[3] == 0 ? core2 : (point[3]*point[3] + core2) * 0.5);
        const double a = z + s[6] * 0.5, e = z - s[6] * 0.5;
        const double w = (a/sqrt(a*a + h2) - e/sqrt(e*e + h2)) / h2;
        value = value + cross(u, perp) * (1e-7 * s[9] * w);
    }
    HD void write(double *out, int, const double *) const { store(out, value); }
};

// Fuse the Lorentz product into the field kernel, leaving just the
// ordered scatter to the two segment endpoints in Rust.
struct Load : Field {
    static constexpr int inputs = 8;
    HD void write(double *out, int, const double *p) const {
        store(out, p[3] == 0 ? value : cross(vec(p + 4), value) * p[7]);
    }
};

struct Density {
    static constexpr int width = 15;
    static constexpr int inputs = 4;
    static constexpr int outputs = 1;
    double value = 0;
    HD void add(const double *point, const double *frame) {
        constexpr double pi = 3.14159265358979323846;
        const V d = vec(point) - vec(frame);
        double product = 1;
        for (int k = 0; k < 3; ++k) {
            const double s = frame[12+k];
            const double z = dot(d, vec(frame + 3 + 3*k));
            product *= s / (pi * (s*s + z*z));
        }
        value += product;
    }
    HD void write(double *out, int n, const double *) const { *out = value / n; }
};

#ifdef __CUDACC__
template<class Op>
__global__ void sample_kernel(int n, const double *data, int m, const double *points, double *out) {
    constexpr int width = Op::width;
    __shared__ double tile[threads * width];
    const size_t i = blockIdx.x * threads + threadIdx.x;
    Op sum{};
    // Tail threads must still load the tile and participate in both barriers.
    for (size_t start = 0; start < n; start += threads) {
        const int size = n - start < threads ? n - start : threads;
        for (int k = threadIdx.x; k < size * width; k += threads)
            tile[k] = data[start * width + k];
        __syncthreads();
        if (i < m)
            for (int j = 0; j < size; ++j) sum.add(points + Op::inputs*i, tile + j*width);
        __syncthreads();
    }
    if (i < m) sum.write(out + Op::outputs*i, n, points + Op::inputs*i);
}
#endif

template<class Op>
int sample(int n, const double *data, int m, const double *points, double *out) {
    return checked([&] {
        require(n > 0 && m > 0 && data && points && out, "invalid sample buffers");
        const size_t input = size_t(n) * Op::width, output = size_t(m) * Op::outputs;
        finite_array(data, input);
        const size_t coords = size_t(m) * Op::inputs;
        finite_array(points, coords);
#ifdef __CUDACC__
        Buffer<double> src(data, input), p(points, coords), dst(output);
        sample_kernel<Op><<<1 + (m-1)/threads, threads>>>(n, src.ptr, m, p.ptr, dst.ptr);
        cuda_check(cudaGetLastError());
        dst.read(out);
#else
        for (size_t i = 0; i < size_t(m); ++i) {
            Op sum{};
            const double *point = points + Op::inputs*i;
            for (size_t j = 0; j < size_t(n); ++j) sum.add(point, data + j*Op::width);
            sum.write(out + i*Op::outputs, n, point);
        }
#endif
        finite_array(out, output);
    });
}

// Continuous segment pair potential from src/em.rs segment_neumann.
// Keep the same perpendicular and near-parallel branches as the CPU solver.
HD double primitive(double x, double h) { return x * asinh(x / h) - hypot(x, h); }

HD double edge_term(V p, V q, V axis) {
    const V edge = q - p;
    const double len = norm(edge);
    const V normal = cross(edge, axis) * (1.0 / len);
    return dot(p, normal) * 2.0 * atanh(len / (norm(p) + norm(q)));
}

HD double angle(V p, V q, V r) {
    const double a = norm(p), b = norm(q), c = norm(r);
    const double denom = a*b*c + dot(p,q)*c + dot(q,r)*a + dot(r,p)*b;
    return atan2(dot(p, cross(q, r)), denom);
}

HD double neumann(const double *a, const double *b) {
    const V u = vec(a+3), v = vec(b+3);
    const double cosine = dot(u, v);
    if (fabs(cosine) < 1e-15) return 0;
    const V d = vec(a) - vec(b);
    const double core2 = (a[7]*a[7] + b[7]*b[7]) * 0.5;
    const V uv = cross(u, v);
    const double sine = norm(uv);
    if (sine < 1e-7) {
        const double z = dot(d, u);
        const V perp = d - u * z;
        const double h = sqrt(dot(perp, perp) + core2);
        const double p = (a[6] + b[6]) * 0.5, q = (a[6] - b[6]) * 0.5;
        return cosine * (primitive(z+p, h) + primitive(z-p, h)
                         - primitive(z+q, h) - primitive(z-q, h));
    }
    const V axis = uv * (1.0 / sine);
    const double plane = dot(d, axis);
    const double h = sqrt(plane*plane + core2);
    const V projected = d + axis * (h - plane);
    const V x = vec(a+11) * 0.5, y = vec(b+11) * 0.5;
    const V p = projected-x-y, q = projected+x-y, r = projected+x+y, s = projected-x+y;
    double integral = edge_term(p,q,axis) + edge_term(q,r,axis)
                    + edge_term(r,s,axis) + edge_term(s,p,axis);
    integral -= 2.0 * h * angle(p,q,r);
    integral -= 2.0 * h * angle(p,r,s);
    return cosine * integral / sine;
}

// Each block sums the lower triangle for one receiving segment and one
// source bundle. Use O(n * bundles) partials instead of an n-by-n pair list.
// The host mirrors off-diagonal segment pairs into the transposed entry.
HD double matrix_row(int row, int bundles, const double *segments,
                     const int *offset, const int *indices, int lane, int stride) {
    const int i = row / bundles, coil = row % bundles;
    const double *a = segments + 14ULL*i;
    double sum = 0;
    for (int pos = offset[coil] + lane; pos < offset[coil+1]; pos += stride) {
        const int j = indices[pos];
        if (j > i) break;
        const double *b = segments + 14ULL*j;
        const double m = 1e-7 * a[8] * b[8] * neumann(a, b);
        sum += (i != j && a[10] == b[10]) ? 2.0*m : m;
    }
    return sum;
}

#ifdef __CUDACC__
__global__ void matrix_kernel(int bundles, const double *segments, const int *offset,
                              const int *indices, double *rows) {
    __shared__ double partial[threads / warp];
    const int row = blockIdx.x;
    const int lane = threadIdx.x % warp;
    double sum = matrix_row(row, bundles, segments, offset, indices, threadIdx.x, threads);
    sum = warp_sum(sum);
    if (lane == 0) partial[threadIdx.x / warp] = sum;
    __syncthreads();
    if (threadIdx.x < warp) {
        sum = warp_sum(lane < threads / warp ? partial[lane] : 0.);
        if (lane == 0) rows[row] = sum;
    }
}
#endif
} // namespace

extern "C" const char *gpu_error() { return diagnostic; }

extern "C" int gpu_info(char *buf, int capacity) {
    return checked([&] {
        require(buf && capacity > 0, "invalid device info buffer");
#ifdef __CUDACC__
        int device;
        cudaDeviceProp prop{};
        cuda_check(cudaGetDevice(&device));
        cuda_check(cudaGetDeviceProperties(&prop, device));
        const int len = std::snprintf(buf, capacity, "CUDA %s sm_%d%d", prop.name, prop.major, prop.minor);
#else
        const int len = std::snprintf(buf, capacity, "CPU FP64 host mirror");
#endif
        require(len >= 0 && len < capacity, "device info buffer too short");
    });
}

extern "C" int gpu_fields(int n, const double *segments, int m, const double *points, double *out) {
    return sample<Field>(n, segments, m, points, out);
}

extern "C" int gpu_loads(int n, const double *segments, int m, const double *points, double *out) {
    return sample<Load>(n, segments, m, points, out);
}

extern "C" int gpu_pdf(int n, const double *frames, int m, const double *points, double *out) {
    return sample<Density>(n, frames, m, points, out);
}

extern "C" int gpu_matrix(int n, const double *segments, int bundles, double *matrix) {
    return checked([&] {
        require(n > 0 && bundles > 0 && n <= INT_MAX / bundles && bundles <= n && segments && matrix,
                "invalid matrix dimensions or buffers");
        finite_array(segments, 14ULL*n);
        // Sorted per-coil indices also support interleaved segments.
        std::vector<int> offset(bundles+1), indices(n);
        for (int i = 0; i < n; ++i) {
            const double c = segments[14ULL*i+10];
            require(c >= 0 && c < bundles && int(c) == c, "invalid segment coil index");
            ++offset[int(c)+1];
        }
        for (int j = 1; j <= bundles; ++j) offset[j] += offset[j-1];
        auto next = offset;
        for (int i = 0; i < n; ++i) indices[next[int(segments[14ULL*i+10])]++] = i;

        const int count = n * bundles;
        std::vector<double> rows(count);
#ifdef __CUDACC__
        Buffer<double> s(segments, 14ULL*n), dst(count);
        Buffer<int> starts(offset.data(), offset.size()), ids(indices.data(), indices.size());
        matrix_kernel<<<count, threads>>>(bundles, s.ptr, starts.ptr, ids.ptr, dst.ptr);
        cuda_check(cudaGetLastError());
        dst.read(rows.data());
#else
        for (int row = 0; row < count; ++row)
            rows[row] = matrix_row(row, bundles, segments, offset.data(), indices.data(), 0, 1);
#endif
        std::fill_n(matrix, bundles*bundles, 0.0);
        for (int i = 0; i < n; ++i) {
            const int a = int(segments[14ULL*i+10]);
            for (int b = 0; b < bundles; ++b) {
                const double term = rows[i*bundles+b];
                matrix[a*bundles+b] += term;
                if (a != b) matrix[b*bundles+a] += term;
            }
        }
        finite_array(matrix, bundles*bundles);
    });
}

extern "C" int gpu_screen(int n, const double *geom, double core, double *out, double *energy) {
    return checked([&] {
        require(n > 0 && n <= INT_MAX / 3 && geom && out && energy &&
                core > 0 && std::isfinite(core), "invalid screening buffers or core");
        finite_array(geom, 6ULL*n);
        const size_t count = 2ULL*n;
        std::vector<double> sources(6*count), energies(3ULL*n);
        for (size_t j = 0; j < count; ++j) {
            const double *p = geom + 6*(j/2);
            const double q = (j % 2 ? 1 : -1) / sqrt(12.0);
            for (int k = 0; k < 3; ++k) {
                sources[k*count+j] = p[k] + q*p[k+3];
                sources[(k+3)*count+j] = p[k+3] * 0.5;
            }
        }
#ifdef __CUDACC__
        Buffer<double> g(geom, 6ULL*n), src(sources.data(), sources.size());
        Buffer<double> dst(9ULL*n), sums(energies.size());
        constexpr int per_block = threads / warp;
        screen_kernel<<<1 + (3*n-1)/per_block, threads>>>(n, g.ptr, src.ptr, core*core, dst.ptr, sums.ptr);
        cuda_check(cudaGetLastError());
        dst.read(out);
        sums.read(energies.data());
#else
        for (int i = 0; i < 3*n; ++i)
            screen_point(i, geom, sources.data(), count, core*core, out, energies.data());
#endif
        *energy = 0;
        for (double e : energies) *energy += e;
        finite_array(out, 9ULL*n);
        require(std::isfinite(*energy) && *energy > 0, "invalid screen energy");
    });
}
