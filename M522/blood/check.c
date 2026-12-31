#define _POSIX_C_SOURCE 200809L
#include "blood_grad.h"
#include "pool.h"
#include <fcntl.h>
#include <float.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

_Static_assert(sizeof(double)==8 && DBL_MANT_DIG==53 && sizeof(size_t)==8,
               "64-bit host with FP64 required");
int32_t blood_norms(const double *,size_t,const double *,size_t,
                    const double *,size_t,double *,size_t);

int32_t blood_roundtrip(const double *,size_t,uint64_t,uint64_t,uint64_t,double *,size_t);

typedef struct {
    const void *mapping;
    size_t bytes, cells, faces, stride;
    int step;
    const int32_t *off, *dst;
    const double *coeff, *delta, *inv, *flux, *state, *ref;
} Frame;

typedef struct {
    const Frame *frame;
    double *grad, *lower, *row;
    double sums[6][21];
} Job;

static int valid(const Frame *f) {
    if (f->off[0]!=0 || (size_t)f->off[f->cells]!=f->faces) return 0;
    for (size_t i=0; i<f->cells; ++i)
        if (f->off[i+1]<=f->off[i] || f->inv[i]<=0) return 0;
    for (size_t k=0; k<f->faces; ++k)
        if ((size_t)f->dst[k]>=f->stride) return 0;
    for (const double *x=f->coeff; x!=f->ref+15*f->cells; ++x)
        if (!isfinite(*x)) return 0;
    return 1;
}

/* The exporter pads only after the two i32 spans, to align FP64 inputs.
 * Cap counts before size arithmetic or allocating any output arrays. */
static int load(Frame *f, const char *path) {
    const uint16_t one=1;
    struct stat st;
    int fd=open(path,O_RDONLY);
    if (fd<0) return 0;
    if (fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<24 ||
        st.st_size>2000000000 || *(const unsigned char *)&one!=1) {
        close(fd);
        return 0;
    }
    f->bytes=(size_t)st.st_size;
    void *base=mmap(NULL,f->bytes,PROT_READ,MAP_PRIVATE,fd,0);
    close(fd);
    if (base==MAP_FAILED) return 0;
    f->mapping=base;
    if (memcmp(base,"OSPREY22",8)) return 0;
    const int32_t *head=base;
    f->step=head[2];
    size_t n=f->cells=head[3], d=f->faces=head[4], v=f->stride=head[5];
    if (f->step<1 || !n || n>2000000 || d<n || d>20000000 || v<n || v>n+d) return 0;
    size_t pad=(n+1+d)%2;
    if (24+4*(n+1+d+pad)+8*(8*d+16*n+4*v)!=f->bytes) return 0;
    f->off=head+6;
    f->dst=f->off+n+1;
    f->coeff=(const double *)(f->dst+d+pad);
    f->delta=f->coeff+4*d;
    f->inv=f->delta+3*d;
    f->flux=f->inv+n;
    f->state=f->flux+d;
    f->ref=f->state+4*v;
    return valid(f);
}

static int distinct(const Frame *a,const Frame *b) {
    return a->step!=b->step && a->cells==b->cells && a->faces==b->faces &&
           a->stride==b->stride &&
           !memcmp(a->off,b->off,(const char *)a->flux-(const char *)a->off) &&
           memcmp(a->flux,b->flux,8*(a->faces+4*a->stride));
}

static int evaluate(void *ctx,int index,int workers) {
    Job *job=ctx;
    const Frame *f=job->frame;
    size_t n=f->cells,d=f->faces,v=f->stride;
    int32_t first=n*index/workers, last=n*(index+1)/workers;
    size_t len=last-first;
    double *g=job->grad+20*first,*r=job->row+7*first;
    if (blood_fused(first,last,f->off,n+1,f->dst,d,f->coeff,4*d,
                    f->delta,3*d,f->state,4*v,f->inv,n,g,20*len)!=1) return 0;
    if (blood_upwind(first,last,f->off,n+1,f->dst,d,f->flux,d,f->state,4*v,f->inv,n,
                     job->lower+f->off[first],f->off[last]-f->off[first],r,7*len)!=1) return 0;
    return blood_norms(g,20*len,r,7*len,f->ref+15*first,15*len,job->sums[index],21)==1;
}

static double seconds(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC,&ts)) return NAN;
    return (double)ts.tv_sec+1e-9*ts.tv_nsec;
}

static int check(Pool *pool,int workers,const Frame *f,int diagnostic) {
    size_t n=f->cells;
    Job job={.frame=f};
    job.grad=malloc((27*n+f->faces)*sizeof(double));
    if (!job.grad) return 0;
    job.row=job.grad+20*n;
    job.lower=job.row+7*n;
    double start=seconds();
    int ok=pool_run(pool,workers,evaluate,&job);
    double ms=1000*(seconds()-start);
    free(job.grad);
    if (!ok || !isfinite(ms) || ms<=0) return 0;
    double rel[7], max_abs=0., max_rel=0.;
    for (int k=0;k<7;k++) {
        double diff=0., norm=0.;
        for (int w=0;w<workers;w++) {
            const double *s=job.sums[w];
            diff+=s[k];
            norm+=s[k+7];
            max_abs=fmax(max_abs,s[k+14]);
        }
        if (!isfinite(diff) || !isfinite(norm)) return 0;
        rel[k]=norm==0. ? (diff==0. ? 0. : INFINITY) : sqrt(diff/norm);
        max_rel=fmax(max_rel,rel[k]);
    }
    if (!isfinite(max_rel) || !isfinite(max_abs)) return 0;
    int pass=max_rel<=1.e-9 && max_abs<=1.e-5;
    if (!diagnostic) {
        fprintf(stderr,"Blood step %d: %zu cells, max relative L2 %.3g, max absolute %.3g, %.2f ms\n",
                f->step,n,max_rel,max_abs,ms);
        if (!pass) return 0;
        printf("{\"step\":%d,\"cells\":%zu,\"directed_faces\":%zu,\"check_ms\":%.6f,",
               f->step,n,f->faces,ms);
    } else {
        printf("\"within_fp64_limits\":%s,",pass?"true":"false");
    }
    printf("\"max_abs\":%.15g,\"relative_l2\":[",max_abs);
    for (int k=0;k<7;k++) printf("%s%.15g",k?",":"",rel[k]);
    printf("]}");
    return 1;
}

/* Scratch copies only. Each variant starts from the unmodified solver fields. */
static int sensitivity(Pool *pool,int workers,const Frame *original) {
    Frame f=*original;
    size_t d=f.faces;
    struct Variant {
        const char *name;
        const double **target;
        size_t count, stride, first, stop, extra_delta;
    } variants[]={
        {"area",&f.coeff,4*d,4,0,3,0},
        {"weight",&f.coeff,4*d,4,3,4,0},
        {"displacement",&f.delta,3*d,1,0,1,0},
        {"weight_displacement",&f.coeff,4*d,4,3,4,3*d},
        {"area_weight_displacement",&f.coeff,4*d,1,0,1,3*d},
        {"inverse_volume",&f.inv,f.cells,1,0,1,0},
        {"flux",&f.flux,d,1,0,1,0},
        {"p_U",&f.state,4*f.stride,1,0,1,0}
    };
    printf("{\"step\":%d,\"packed_input_bytes\":%zu,\"variants\":[",
           f.step,f.bytes-24-120*f.cells);
    for (size_t k=0;k<sizeof variants/sizeof variants[0];k++) {
        struct Variant v=variants[k];
        f=*original;
        double *scratch=malloc(8*(v.count+v.extra_delta));
        if (!scratch) return 0;
        int ok=blood_roundtrip(*v.target,v.count,v.stride,v.first,v.stop,scratch,v.count)==1;
        *v.target=scratch;
        if (v.extra_delta) {
            ok=ok && blood_roundtrip(f.delta,v.extra_delta,1,0,1,scratch+v.count,v.extra_delta)==1;
            f.delta=scratch+v.count;
        }
        printf("%s{\"rounded\":\"%s\",\"potential_bytes_saved\":%zu,",k?",":"",
               v.name,4*((v.count/v.stride)*(v.stop-v.first)+v.extra_delta));
        ok=ok && check(pool,workers,&f,1);
        free(scratch);
        if (!ok) return 0;
    }
    printf("]}");
    return 1;
}

int main(int argc,char **argv) {
    int probe=argc>1 && !strcmp(argv[1],"--storage");
    if (probe) { argc--; argv++; }
    enum { MAX_FRAMES=8 };
    Frame frames[MAX_FRAMES]={0};
    int count=argc-2;
    if (count<2 || count>MAX_FRAMES || strlen(argv[1])!=1 || !strchr("123456",argv[1][0]))
        return 2;
    int workers=argv[1][0]-'0', ok=0;
    Pool *pool=pool_create(workers);
    if (!pool) return 1;
    printf("{\"precision\":\"FP64\",\"blood\":\"0.0.28\",\"workers\":%d,"
           "\"fields\":[\"grad_p\",\"grad_Ux\",\"grad_Uy\",\"grad_Uz\","
           "\"bounded_x\",\"bounded_y\",\"bounded_z\"],\"frames\":[",workers);
    for (int i=0;i<count;i++) {
        if (!load(&frames[i],argv[2+i]) || frames[i].cells<(size_t)workers) {
            fprintf(stderr,"Invalid M5.22 checkpoint %s\n",argv[2+i]);
            goto done;
        }
        for (int j=0;j<i;j++) if (!distinct(&frames[i],&frames[j])) {
            fprintf(stderr,"Need distinct steps, changed fields and the same mesh\n");
            goto done;
        }
        if (i) printf(",");
        if (probe) {
            if (!sensitivity(pool,workers,&frames[i])) goto done;
        } else if (!check(pool,workers,&frames[i],0)) goto done;
    }
    printf("],\"status\":\"%s\"}\n",probe?"STORAGE_SENSITIVITY_ONLY":"PASS");
    ok=!fflush(stdout) && !ferror(stdout);
done:
    for (int i=0;i<count;i++)
        if (frames[i].mapping) munmap((void *)frames[i].mapping,frames[i].bytes);
    pool_destroy(pool);
    return ok?0:1;
}
