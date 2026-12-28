// O2d floating-point search only. The independent interval verifier owns acceptance.
// For mirrored five-ring coils of equal height there are only 2k-1 axial
// differences per pack pair. Reuse them across all k rows of receiving cells.
#include <cmath>
#include <cstdio>
#include <vector>

#ifdef __CUDACC__
#include <cuda_runtime.h>
#define HD __host__ __device__ inline
#else
#define HD inline
#endif

// This type is in the C entry point. An anonymous namespace gives it
// internal linkage, which hides response from ctypes in the CUDA build.
struct Pack { double r, z, w, h; };
static_assert(sizeof(Pack) == 4 * sizeof(double));

namespace {
constexpr double pi = 3.14159265358979323846;
constexpr int pairs = 3 * 5;  // bottom, intermediate and central receivers
struct Sum { double mutual, radial, axial; };

HD void accumulate(Sum &u, double r, double a, double dz, double core) {
    // Same softened circular filament formula as circular.hpp. Use the
    // complementary parameter directly at near-coincidence.
    const double b = dz*dz + core*core;
    const double q = (r+a)*(r+a) + b;
    const double t = (r-a)*(r-a) + b;
    const double m = 4*r*a/q;
    double x = 1., y = sqrt(t/q), correction = m/2;
    for (int i = 0; i < 10; ++i) {
        const double half_diff = (x-y)/2;
        correction += (1<<i) * (half_diff*half_diff);
        const double next = (x+y)/2;
        y = sqrt(x*y);
        x = next;
    }
    const double K = pi/(2*x), E = K*(1-correction);
    const double root = sqrt(q), g = 2.e-7/root;
    u.mutual += 2.e-7*pi*root*((2-m)*K - 2*E);
    u.radial += g*dz/r*(-K + (a*a+r*r+b)*E/t);
    u.axial += g*(K + (a*a-r*r-b)*E/t);
}

HD void row(int idx, int k, const Pack *all, Sum *out) {
    const int j = idx % k, offset = idx/k % (2*k-1) - (k-1);
    const int pair = idx/k/(2*k-1);
    const Pack *p = all + 5*(pair/pairs);
    const Pack u = p[pair%pairs/5], v = p[pair%5];
    const double r = u.r + u.w*(2*j+1-k)/(2*k);
    const double dz = (u.z-v.z) + u.h*offset/k;
    const double core = 0.2235*(fmin(p[0].w, fmin(p[1].w,p[2].w)) + u.h)/k;
    Sum total{};
    for (int i = 0; i < k; ++i)
        accumulate(total, r, v.r + v.w*(2*i+1-k)/(2*k), dz, core);
    out[idx] = total;
}

HD void combine(int idx, int k, const Sum *rows, double *out) {
    const int pair = idx/(k*k), cell = idx%(k*k);
    const int start = pair*(2*k-1)*k + cell;
    Sum u{};
    for (int i = 0; i < k; ++i) {
        const Sum v = rows[start+i*k];
        u.mutual += v.mutual;
        u.radial += v.radial;
        u.axial += v.axial;
    }
    double *dest = out + pair*3*k*k + cell;
    dest[0] = u.mutual/(k*k);
    dest[k*k] = u.radial/(k*k);
    dest[2*k*k] = u.axial/(k*k);
}

#ifdef __CUDACC__
__global__ void rows_kernel(int n, int k, const Pack *all, Sum *rows) {
    const int idx = blockIdx.x*blockDim.x + threadIdx.x;
    if (idx < n) row(idx, k, all, rows);
}

__global__ void combine_kernel(int n, int k, const Sum *rows, double *out) {
    const int idx = blockIdx.x*blockDim.x + threadIdx.x;
    if (idx < n) combine(idx, k, rows, out);
}

template<class T> struct Buffer {
    T *ptr = nullptr;
    ~Buffer() { if (ptr) cudaFree(ptr); }
};
#define TRY(call) do { const auto err = (call); if (err != cudaSuccess) return cudaGetErrorString(err); } while (0)
#endif
} // namespace

extern "C" const char *device_name(char *name, int size) {
#ifdef __CUDACC__
    int device;
    cudaDeviceProp prop{};
    TRY(cudaGetDevice(&device));
    TRY(cudaGetDeviceProperties(&prop, device));
    std::snprintf(name, size, "CUDA %s sm_%d%d", prop.name, prop.major, prop.minor);
#else
    std::snprintf(name, size, "CPU FP64");
#endif
    return nullptr;
}

// Inputs [batch,5,4] in metres. Results [batch,3,5,3,k,k] in H, T/A, T/A.
// Limit both workspace size and indexing to what fits in signed int.
extern "C" const char *response(int batch, int k, const Pack *src, double *out) {
    if (!src || !out || batch <= 0 || batch > 256 || k < 16 || k > 128 || k%16)
        return "bad batch or grid";
    const int nrow = batch*pairs*(2*k-1)*k, ncell = batch*pairs*k*k;
#ifdef __CUDACC__
    Buffer<Pack> packs;
    Buffer<Sum> rows;
    Buffer<double> result;
    const size_t input_bytes = 5*batch*sizeof(Pack), output_bytes = 3*ncell*sizeof(double);
    TRY(cudaMalloc(&packs.ptr, input_bytes));
    TRY(cudaMalloc(&rows.ptr, nrow*sizeof(Sum)));
    TRY(cudaMalloc(&result.ptr, output_bytes));
    TRY(cudaMemcpy(packs.ptr, src, input_bytes, cudaMemcpyHostToDevice));
    rows_kernel<<<(nrow+127)/128,128>>>(nrow, k, packs.ptr, rows.ptr);
    TRY(cudaGetLastError());
    combine_kernel<<<(ncell+127)/128,128>>>(ncell, k, rows.ptr, result.ptr);
    TRY(cudaGetLastError());
    TRY(cudaMemcpy(out, result.ptr, output_bytes, cudaMemcpyDeviceToHost));
#else
    try {
        std::vector<Sum> rows(nrow);
        for (int i = 0; i < nrow; ++i) row(i, k, src, rows.data());
        for (int i = 0; i < ncell; ++i) combine(i, k, rows.data(), out);
    } catch (const std::bad_alloc &) {
        return "host workspace allocation failed";
    }
#endif
    return nullptr;
}
