#ifndef OSPREY_KERNEL_H
#define OSPREY_KERNEL_H
#include <stdio.h>
#include "mesh.h"
#include "pool.h"

typedef enum { SCALAR, FUSED, ASSEMBLE, BOTH } Op;
typedef struct {
    double grad[20*NC];
    double row[7*NC], lower[ND];
} Result;
typedef struct { const Mesh *mesh; Result *out; } Job;
typedef struct {
    const Job *jobs;
    int count;
    Op op;
} Batch;

typedef struct {
    int32_t step, count;
    int32_t perm[NC], index[NC], cell[NC];
    double ref[NC][15];
} Snapshot;

int load_snapshot(const char *path, Snapshot *s, Mesh *m);
void reorder(const Snapshot *s, const Mesh *orig, Mesh *sorted);
int evaluate_batch(void *batch, int worker, int workers);
int check_fields(const Snapshot *s, Job job, int reordered, Op op,
                 const Result *scalar, double errors[7], double *max_abs);
#endif
