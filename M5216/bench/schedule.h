#ifndef OSPREY_SCHEDULE_H
#define OSPREY_SCHEDULE_H
#include "kernel.h"

enum { WIDTH=6, MAX_PLANS=32 };
typedef struct { int active,slots; } Plan;
typedef struct { Plan plan; double cost; } Trial;

// Width is a hard budget shared among slots, never a per-slot multiplier.
int dispatch(Pool *pool,Plan plan,const Job *jobs,int ready);
int candidates(Plan *choices,int ready,int cap);
Plan select_plan(const Trial *trials,int n);
#endif
