#include "mesh.h"
#include <float.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

/* This benchmark has one supported OpenFOAM topology. Pin both variable
 * lengths before allocating. No caller-controlled sizes reach malloc. */
enum { POINTS = 513461, INDICES = 5692539 };
_Static_assert(sizeof(double) == 8 && DBL_MANT_DIG == 53, "FP64 required");

typedef struct {
    int32_t owner[NF], neighbour[NI], offset[NF+1], index[INDICES];
    double point[POINTS][3], centre[NC][3], flux[NF];
    int32_t forward[NC], reverse[NC];
} Geometry;

typedef struct {
    double area[3], centre[3];
} Face;

static int read_arrays(FILE *in, Geometry *g, Mesh *m) {
    return fread(g->owner, sizeof g->owner, 1, in) == 1 &&
           fread(g->neighbour, sizeof g->neighbour, 1, in) == 1 &&
           fread(g->offset, sizeof g->offset, 1, in) == 1 &&
           fread(g->index, sizeof g->index, 1, in) == 1 &&
           fread(g->point, sizeof g->point, 1, in) == 1 &&
           fread(g->centre, sizeof g->centre, 1, in) == 1 &&
           fread(m->inv, sizeof m->inv, 1, in) == 1 &&
           fread(g->flux, sizeof g->flux, 1, in) == 1 &&
           fread(m->field, sizeof m->field, 1, in) == 1;
}

static int finite3(const double a[3]) {
    return isfinite(a[0]) && isfinite(a[1]) && isfinite(a[2]);
}

static int validate(const Geometry *g, Mesh *m) {
    if (g->offset[0] != 0 || g->offset[NF] != INDICES) return 0;
    for (int i = 0; i < POINTS; ++i)
        if (!finite3(g->point[i])) return 0;
    for (int i = 0; i < INDICES; ++i)
        if (g->index[i] < 0 || g->index[i] >= POINTS) return 0;
    for (int f = 0; f < NF; ++f) {
        int32_t end = g->offset[f+1];
        if (end > INDICES || end < g->offset[f]+3) return 0;
        if (g->owner[f] < 0 || g->owner[f] >= NC || !isfinite(g->flux[f])) return 0;
        if (f < NI && (g->neighbour[f] < 0 || g->neighbour[f] >= NC ||
                       g->neighbour[f] == g->owner[f])) return 0;
    }
    for (int i = 0; i < NC; ++i) {
        if (!finite3(g->centre[i]) || !isfinite(m->inv[i]) || m->inv[i] <= 0.) return 0;
        m->inv[i] = 1. / m->inv[i];
        if (!isfinite(m->inv[i])) return 0;
    }
    for (int i = 0; i < 4*NV; ++i)
        if (!isfinite(m->field[i])) return 0;
    return 1;
}

/* Stable CSR order for the concatenated owner then neighbour records. */
static int set_cursors(Geometry *g, Mesh *m) {
    memset(m->off, 0, sizeof m->off);
    memset(g->reverse, 0, sizeof g->reverse);
    for (int f = 0; f < NF; ++f) ++m->off[g->owner[f]+1];
    for (int f = 0; f < NI; ++f) ++g->reverse[g->neighbour[f]];
    for (int i = 0; i < NC; ++i) {
        g->forward[i] = m->off[i];
        int32_t boundary = m->off[i] + m->off[i+1];
        m->off[i+1] = boundary + g->reverse[i];
        if (m->off[i+1] <= m->off[i]) return 0;
        g->reverse[i] = boundary;
    }
    return m->off[NC] == ND;
}

static double dot(const double a[3], const double b[3]) {
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
}

/* Each polygon contributes one oriented area vector. Its centre is the
 * area-weighted centroid of a triangle fan about the mean of its corners. */
static int polygon(const Geometry *g, int f, Face *face) {
    int lo = g->offset[f], hi = g->offset[f+1];
    double ref[3] = {0}, total = 0.;
    for (int i = lo; i < hi; ++i)
        for (int d = 0; d < 3; ++d) ref[d] += g->point[g->index[i]][d];
    for (int d = 0; d < 3; ++d) ref[d] /= hi-lo;

    *face = (Face){0};
    for (int i = lo; i < hi; ++i) {
        const double *a = g->point[g->index[i]];
        const double *b = g->point[g->index[i+1 == hi ? lo : i+1]];
        double x[3], y[3];
        for (int d = 0; d < 3; ++d) {
            x[d] = a[d]-ref[d];
            y[d] = b[d]-ref[d];
        }
        double cross[3] = {x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2], x[0]*y[1]-x[1]*y[0]};
        double weight = sqrt(dot(cross,cross));
        total += weight;
        for (int d = 0; d < 3; ++d) {
            face->area[d] += cross[d];
            face->centre[d] += (a[d]+b[d]+ref[d]) * weight;
        }
    }
    if (!isfinite(total) || total <= 0.) return 0;
    for (int d = 0; d < 3; ++d) {
        face->area[d] *= .5;
        face->centre[d] /= 3.*total;
    }
    return finite3(face->centre) && finite3(face->area) && dot(face->area,face->area) > 0.;
}

static int write_record(Mesh *m, int slot, int neighbour, const double cell[3],
                        const Face *face, double sign, double flux) {
    m->nei[slot] = neighbour;
    m->flux[slot] = sign * flux;
    for (int d = 0; d < 3; ++d) {
        m->coeff[slot][d] = sign * face->area[d];
        m->delta[slot][d] = face->centre[d] - cell[d];
    }
    return finite3(m->delta[slot]);
}

static int assemble(Geometry *g, Mesh *m) {
    if (!set_cursors(g,m)) return 0;
    for (int f = 0; f < NF; ++f) {
        Face face;
        if (!polygon(g,f,&face)) return 0;
        int owner = g->owner[f], neighbour = f < NI ? g->neighbour[f] : NC+f-NI;
        int a = g->forward[owner]++;
        if (!write_record(m,a,neighbour,g->centre[owner],&face,1.,g->flux[f])) return 0;
        if (f >= NI) {
            m->coeff[a][3] = 0.;  /* use the supplied boundary value */
            continue;
        }
        int b = g->reverse[neighbour]++;
        if (!write_record(m,b,owner,g->centre[neighbour],&face,-1.,g->flux[f])) return 0;
        double od = fabs(dot(face.area,m->delta[a]));
        double nd = fabs(dot(face.area,m->delta[b]));
        if (!isfinite(od+nd) || od+nd <= 0.) return 0;
        m->coeff[a][3] = nd/(od+nd);
        m->coeff[b][3] = 1. - m->coeff[a][3];
    }
    return 1;
}

int mesh_load(FILE *in, Mesh *m) {
    const uint16_t one = 1;
    int32_t sizes[2];
    if (!in || !m || *(const unsigned char *)&one != 1) return 0;
    if (fread(sizes, sizeof sizes, 1, in) != 1 ||
        sizes[0] != POINTS || sizes[1] != INDICES) return 0;
    Geometry *g = malloc(sizeof *g);
    if (!g) return 0;
    int ok = read_arrays(in,g,m) && validate(g,m) && assemble(g,m);
    free(g);
    return ok;
}
