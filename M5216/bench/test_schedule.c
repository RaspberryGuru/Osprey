#include "schedule.h"
#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x) do { if (!(x)) {fprintf(stderr,"check failed at %d\n",__LINE__);exit(1);} } while(0)
static Job jobs[WIDTH+1];
static atomic_int seen[WIDTH+1][WIDTH];
static int fail;

// Test dispatch with a slot recorder instead of a numerical workload.
int evaluate_batch(void *ctx,int lane,int total) {
    Batch *b=ctx;
    int job=(int)(b->jobs-jobs)+lane%b->count;
    CHECK(b->op==BOTH && lane<total && job>=0 && job<=WIDTH);
    atomic_fetch_add(&seen[job][lane/b->count],1);
    return !fail;
}

static void exercise(int cap) {
    Pool *pool=pool_create(cap);
    CHECK(pool);
    for(int n=1;n<=WIDTH+1;++n) {
        Plan list[MAX_PLANS];
        int count=candidates(list,n,cap);
        CHECK(count>0 && count<=MAX_PLANS);
        for(int i=0;i<count;++i) {
            Plan p=list[i];
            CHECK(p.active<=cap && p.slots<=n && p.slots<=p.active);
            CHECK(dispatch(pool,p,jobs,n));
            for(int j=0;j<=WIDTH;++j) {
                int wave=j-j%p.slots;
                int width=n-wave<p.slots?n-wave:p.slots;
                int parts=j<n?1+(p.active-1-j%p.slots)/width:0;
                for(int k=0;k<WIDTH;++k) CHECK(atomic_exchange(&seen[j][k],0)==(k<parts));
            }
        }
    }
    fail=1;
    CHECK(!dispatch(pool,(Plan){cap,1},jobs,2));
    fail=0;
    for(int k=0;k<WIDTH;++k) {
        CHECK(atomic_load(&seen[1][k])==0);
        atomic_store(&seen[0][k],0);
    }
    CHECK(!dispatch(pool,(Plan){cap,cap+1},jobs,1));
    pool_destroy(pool);
}

int main(void) {
    Trial times[]={{{1,1},NAN},{{2,1},103},{{4,2},100},{{2,2},102}};
    Plan a=select_plan(times,4);
    CHECK(a.active==2 && a.slots==2);
    times[2].cost=90;
    CHECK(select_plan(times,4).active==4);
    CHECK(select_plan(times,1).active==0);
    for(int i=1;i<=WIDTH;++i) exercise(i);
    puts("Schedule checks passed for queue depths 1..7 and caps 1..6.");
}
