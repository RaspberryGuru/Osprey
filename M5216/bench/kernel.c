#include "kernel.h"
#include "../blood/blood_grad.h"
#include <math.h>
#include <string.h>

static int read_snapshot(FILE *fp,Snapshot *s,Mesh *m) {
    char sig[8];
    if (fread(sig,1,8,fp)!=8 || memcmp(sig,"OSPREY16",8) ||
        fread(&s->step,4,1,fp)!=1 || (s->step!=240 && s->step!=245) ||
        fread(&s->count,4,1,fp)!=1 || s->count<1 || s->count>NC ||
        !mesh_load(fp,m)) return 0;
    if (fread(s->perm,4,NC,fp)!=NC ||
        fread(s->cell,4,s->count,fp)!=(size_t)s->count ||
        fread(s->ref,sizeof s->ref[0],s->count,fp)!=(size_t)s->count ||
        fgetc(fp)!=EOF || ferror(fp)) return 0;
    for(int i=0;i<NC;++i) s->index[i]=-1;
    for(int i=0;i<NC;++i) {
        int cell=s->perm[i];
        if(cell<0 || cell>=NC || s->index[cell]!=-1) return 0;
        s->index[cell]=i;
    }
    for(int i=0;i<s->count;++i)
        if(s->cell[i]<0 || s->cell[i]>=NC || (i && s->cell[i-1]>=s->cell[i])) return 0;
    // Only the assembled bounded convection operator reads this signed flux.
    // The zeroGradient outlet cancels exactly. Other ghosts use prescribed U.
    for(int k=0;k<ND;++k) {
        int ghost=m->nei[k]-NC;
        if(ghost>=2016 && ghost<2304) m->flux[k]=0;
    }
    return 1;
}

int load_snapshot(const char *path,Snapshot *s,Mesh *m) {
    FILE *fp=fopen(path,"rb");
    if(!fp) return 0;
    int ok=read_snapshot(fp,s,m);
    return fclose(fp)==0 && ok;
}

// Repack complete rows in Morton order. Preserve accumulation order within a
// row, including its boundary faces, and keep ghost indices unchanged.
void reorder(const Snapshot *s,const Mesh *m,Mesh *r) {
    int d=0;
    for(int i=0;i<NC;++i) {
        int j=s->perm[i];
        r->off[i]=d;
        r->inv[i]=m->inv[j];
        for(int f=0;f<4;++f) r->field[f*NV+i]=m->field[f*NV+j];
        for(int k=m->off[j];k<m->off[j+1];++k,++d) {
            int n=m->nei[k];
            r->nei[d]=n<NC ? s->index[n] : n;
            memcpy(r->coeff[d],m->coeff[k],sizeof r->coeff[0]);
            memcpy(r->delta[d],m->delta[k],sizeof r->delta[0]);
            r->flux[d]=m->flux[k];
        }
    }
    r->off[NC]=d;
    for(int f=0;f<4;++f)
        memcpy(r->field+f*NV+NC,m->field+f*NV+NC,(NV-NC)*sizeof(double));
}

// Split by directed face count with no overlapping cell, output or matrix rows.
static int cut(const Mesh *m,int part,int count) {
    if(!part) return 0;
    if(part==count) return NC;
    int target=part*ND/count,lo=0,hi=NC;
    while(lo<hi) {
        int mid=(lo+hi)/2;
        if(m->off[mid]<target) lo=mid+1;
        else hi=mid;
    }
    return lo;
}

static int run_span(Job job,int a,int b,Op op) {
    const Mesh *m=job.mesh;
    Result *r=job.out;
    int n=b-a;
    if(op==SCALAR) {
        for(int f=0;f<4;++f)
            if(blood_grad(a,b,m->off,NC+1,m->nei,ND,&m->coeff[0][0],4*ND,
                &m->delta[0][0],3*ND,m->field+f*NV,NV,m->inv,NC,
                r->grad+5*(f*NC+a),5*n)!=1) return 0;
        return 1;
    }
    if(op!=ASSEMBLE && blood_fused(a,b,m->off,NC+1,m->nei,ND,
        &m->coeff[0][0],4*ND,&m->delta[0][0],3*ND,m->field,4*NV,m->inv,NC,
        r->grad+20*a,20*n)!=1) return 0;
    if(op==FUSED) return 1;
    return blood_upwind(a,b,m->off,NC+1,m->nei,ND,m->flux,ND,m->field,4*NV,
        m->inv,NC,r->lower+m->off[a],m->off[b]-m->off[a],r->row+7*a,7*n)==1;
}

int evaluate_batch(void *ctx,int worker,int workers) {
    const Batch *batch=ctx;
    // Complete slots are assigned round-robin, then extra lanes join a slot.
    int slot=worker%batch->count;
    int part=worker/batch->count;
    int width=1+(workers-1-slot)/batch->count;
    Job job=batch->jobs[slot];
    return run_span(job,cut(job.mesh,part,width),cut(job.mesh,part+1,width),batch->op);
}
