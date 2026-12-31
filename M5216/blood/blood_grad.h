#ifndef OSPREY_BLOOD_KERNELS_H
#define OSPREY_BLOOD_KERNELS_H

#include <stddef.h>
#include <stdint.h>

/* Element counts, never bytes. All input arrays are global and read-only.
 * Each caller exclusively owns out[0..5*(last-first)), where out points
 * to its own slice starting at global index first*5. Success returns 1. */
int32_t blood_grad(int32_t first, int32_t last,
                   const int32_t *offsets, size_t n_offsets,
                   const int32_t *neighbour, size_t n_neighbour,
                   const double *coeff, size_t n_coeff,
                   const double *delta, size_t n_delta,
                   const double *pressure, size_t n_pressure,
                   const double *inv_vol, size_t n_inv_vol,
                   double *out, size_t n_out);

/* Field layout is four contiguous spans of length V (p, Ux, Uy, Uz),
 * including a ghost suffix in each span. The local output is
 * [last-first][4][5], with components (gradX, gradY, gradZ, lo, hi). */
int32_t blood_fused(int32_t first, int32_t last,
                   const int32_t *offsets, size_t n_offsets,
                   const int32_t *neighbour, size_t n_neighbour,
                   const double *coeff, size_t n_coeff,
                   const double *delta, size_t n_delta,
                   const double *field, size_t n_field,
                   const double *inv_vol, size_t n_inv_vol,
                   double *out, size_t n_out);

/* The scalar face flux is signed outward for each directed entry.
 * n_inv_vol gives the number of interior cells. Higher indices are fixed
 * ghosts using signed flux for inflow and outflow. Set zeroGradient
 * boundary flux to zero. Each caller supplies a local offdiag span at
 * offsets[first] and a local [last-first][7] span for diag, rhs, div. */
int32_t blood_upwind(int32_t first, int32_t last,
                    const int32_t *offsets, size_t n_offsets,
                    const int32_t *neighbour, size_t n_neighbour,
                    const double *flux, size_t n_flux,
                    const double *field, size_t n_field,
                    const double *inv_vol, size_t n_inv_vol,
                    double *offdiag, size_t n_offdiag,
                    double *out, size_t n_out);

#endif
