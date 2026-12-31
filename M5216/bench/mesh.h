#ifndef OSPREY_MESH_H
#define OSPREY_MESH_H
#include <stdint.h>
#include <stdio.h>

#define NC 446280
#define NF 1404642
#define NI 1372465
#define NV (NC+NF-NI)
#define ND (NF+NI)

typedef struct {
    int32_t off[NC+1], nei[ND];
    double coeff[ND][4], delta[ND][3], inv[NC], flux[ND], field[4*NV];
} Mesh;

/* Decode one G025 geometry and field payload at the current file position.
 * The caller supplies a heap-allocated Mesh. On failure discard its contents. */
int mesh_load(FILE *in, Mesh *m);
#endif
