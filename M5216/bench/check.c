#include "kernel.h"
#include <math.h>

// The reference is from the original OpenFOAM cell order.
static const double *gradient(const Result *r,Op op,int i,int f) {
    return r->grad+5*(op==SCALAR ? f*NC+i : i*4+f);
}

// Independently sum the face contributions, with no matrix multiplication.
// Validate each off-diagonal, diagonal, source term and residual.
static int check_row(Job job,int i) {
    const Mesh *m=job.mesh;
    const double *row=job.out->row+7*i;
    double diag=0, rhs[3]={0}, residual[3]={0}, bound[3]={0};
    for(int k=m->off[i];k<m->off[i+1];++k) {
        int j=m->nei[k];
        double phi=m->flux[k], w=j<NC ? fmin(0.,phi) : phi;
        if(job.out->lower[k]!=(j<NC?w:0.)) return 0;
        diag-=w;
        for(int f=0;f<3;++f) {
            const double *u=m->field+(f+1)*NV;
            if(j>=NC) rhs[f]-=w*u[j];
            residual[f]+=w*(u[j]-u[i]);
            bound[f]+=fabs(w)*(fabs(u[i])+fabs(u[j]));
        }
    }
    if(!isfinite(diag) || row[0]!=diag) return 0;
    for(int f=0;f<3;++f) {
        if(!isfinite(row[1+f]) || !isfinite(row[4+f]) ||
           fabs(row[1+f]-rhs[f])>2.e-14*(1+fabs(rhs[f])) ||
           fabs(row[4+f]-residual[f]*m->inv[i])>2.e-14*(1+bound[f]*m->inv[i])) return 0;
    }
    return 1;
}

int check_fields(const Snapshot *s,Job job,int sorted,Op op,
                 const Result *scalar,double errors[7],double *max_abs) {
    double norm[7]={0},diff[7]={0};
    *max_abs=0;
    int r=0;
    for(int j=0;j<NC;++j) {
        int i=sorted?s->index[j]:j;
        if(op!=ASSEMBLE) for(int f=0;f<4;++f) {
            double p=job.mesh->field[f*NV+i];
            const double *g=gradient(job.out,op,i,f);
            if(!(g[3]<=p && p<=g[4])) return 0;
            for(int k=0;k<5;++k) {
                if(!isfinite(g[k])) return 0;
                if(scalar) {
                    double ref=gradient(scalar,SCALAR,j,f)[k];
                    if(!(fabs(g[k]-ref)<=1e-11*(1+fabs(ref)))) {
                        fprintf(stderr,"Scalar comparison failed on cell %d, field %d, index %d\n",j,f,k);
                        return 0;
                    }
                }
            }
        }
        if((op==ASSEMBLE || op==BOTH) && !check_row(job,i)) {
            fprintf(stderr,"Matrix check failed on cell %d\n",j);
            return 0;
        }
        if(r==s->count || s->cell[r]!=j) continue;
        for(int k=op==ASSEMBLE?12:0;k<((op==ASSEMBLE||op==BOTH)?15:12);++k) {
            int f=k<12?k/3:k-8;
            double ref=s->ref[r][k];
            double y=k<12?gradient(job.out,op,i,f)[k%3]:job.out->row[7*i+k-8];
            norm[f]+=ref*ref;
            diff[f]+=(y-ref)*(y-ref);
            *max_abs=fmax(*max_abs,fabs(y-ref));
        }
        ++r;
    }
    int ok=r==s->count && *max_abs<=1.e-5;
    for(int f=0;f<7;++f) {
        int used=f<4 ? op!=ASSEMBLE : op==ASSEMBLE || op==BOTH;
        errors[f]=used?sqrt(diff[f]/norm[f]):0;
        if(!(errors[f]<=1.e-9)) ok=0;
    }
    if(!ok) {
        fprintf(stderr,"OpenFOAM comparison failed, max abs %.4g, relative L2",*max_abs);
        for(int k=0;k<7;k++) fprintf(stderr," %.3g",errors[k]);
        fputc('\n',stderr);
    }
    return ok;
}
