#include "schedule.h"
#include <math.h>

int dispatch(Pool *pool,Plan plan,const Job *jobs,int ready) {
    if(!jobs || ready<1 || plan.slots<1 || plan.slots>plan.active ||
       plan.active>WIDTH) return 0;
    for(int i=0;i<ready;i+=plan.slots) {
        int left=ready-i;
        Batch b={jobs+i, left<plan.slots ? left:plan.slots, BOTH};
        if(!pool_run(pool,plan.active,evaluate_batch,&b)) return 0;
    }
    return 1;
}

int candidates(Plan *choices,int ready,int cap) {
    if(ready<1 || cap<1 || cap>WIDTH) return 0;
    int count=0;
    // Include all-on-one, one lane per job, and equal subdivisions. The last
    // partial wave reclaims any spare lanes. Avoid deliberate oversubscription.
    for(int workers=1;workers<=cap;++workers) {
        for(int slots=1;slots<=workers && slots<=ready;++slots) {
            if(workers%slots || (workers<cap && slots<ready && slots!=workers)) continue;
            choices[count++]=(Plan){workers,slots};
        }
    }
    return count;
}

Plan select_plan(const Trial *t,int n) {
    double best=INFINITY;
    for(int i=0;i<n;++i)
        if(t[i].cost>0 && t[i].cost<best) best=t[i].cost;
    Plan pick={0};
    // Within 4% of fastest, use fewer workers, then favour independent jobs.
    for(int i=0;i<n;++i) {
        Plan p=t[i].plan;
        if(!isfinite(t[i].cost) || t[i].cost<=0 || t[i].cost>best*1.04) continue;
        if(!pick.active || p.active<pick.active || (p.active==pick.active && p.slots>pick.slots))
            pick=p;
    }
    return pick;
}
