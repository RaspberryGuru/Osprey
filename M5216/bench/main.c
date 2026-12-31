#ifdef __APPLE__
#define _DARWIN_C_SOURCE 1
#else
#define _POSIX_C_SOURCE 200809L
#endif
#include "schedule.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>

enum { REPS=24, TMAX=WIDTH*7, QMAX=9 };
typedef enum { LAUNCH, RESIDENT, FUSION, MORTON, MATRIX, PIPELINE, LEGACY, END } Stage;
static const char *names[END]={"scalar_launch","scalar_pool","fused","morton",
                                "assembly","combined","legacy_combined"};
static const char *policies[3]={"adaptive","one_per_job","all_on_one"};
typedef struct { int n; double ms[REPS]; } Samples;
typedef struct { Stage stage; int workers; Samples samples; } Timing;
typedef struct { Plan plan; int ready,policy; Samples samples; } Queue;
typedef struct {
    int cap,reps,full,sorted,tcount,qcount;
    double load_ms,reorder_ms,errors[7],abs_error;
    Timing timing[TMAX];
    Queue queue[QMAX];
    Trial train[3][MAX_PLANS];
    int ntrain[3],depth[3],depths;
    Snapshot *snapshot;
    Mesh *original,*morton;
    Result *reference,*scratch;
    Pool *pool;
    Job jobs[WIDTH];
} Study;

static double now_ms(void) {
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) abort();
    return t.tv_sec*1.e3+t.tv_nsec*1.e-6;
}
static double peak_mib(void) {
    struct rusage r;
    if(getrusage(RUSAGE_SELF,&r)) return -1.;
#ifdef __APPLE__
    return r.ru_maxrss/1048576.;
#else
    return r.ru_maxrss/1024.;
#endif
}
static int cmp(const void *a,const void *b) {
    double x=*(const double *)a,y=*(const double *)b;
    return (x>y)-(x<y);
}
static double median(Samples s) {
    qsort(s.ms,s.n,sizeof(double),cmp);
    return .5*(s.ms[s.n/2]+s.ms[(s.n-1)/2]);
}
static double mean(const Samples *s) {
    double t=0;
    for(int i=0;i<s->n;++i) t+=s->ms[i];
    return t/s->n;
}
static void write_samples(FILE *f,const Samples *s) {
    fputc('[',f);
    for(int i=0;i<s->n;++i) fprintf(f,"%s%.6f",i?",":"",s->ms[i]);
    fputc(']',f);
}

static int verify(Study *s,Job job,int sorted,Op op) {
    double e[7],a;
    const Result *prior=job.out==s->reference?NULL:s->reference;
    if(!check_fields(s->snapshot,job,sorted,op,prior,e,&a)) return 0;
    for(int j=0;j<7;++j) s->errors[j]=fmax(e[j],s->errors[j]);
    s->abs_error=fmax(a,s->abs_error);
    return 1;
}

static int setup(Study *s,const char *path) {
    s->pool=pool_create(s->cap);
    s->snapshot=malloc(sizeof(Snapshot));
    s->original=malloc(sizeof(Mesh));
    s->morton=malloc(sizeof(Mesh));
    s->scratch=malloc(sizeof(Result));
    s->reference=malloc(sizeof(Result));
    if(!s->pool||!s->snapshot||!s->original||!s->morton||!s->scratch||!s->reference) return 0;
    double t=now_ms();
    if(!load_snapshot(path,s->snapshot,s->original)) return 0;
    s->load_ms=now_ms()-t;
    t=now_ms();
    reorder(s->snapshot,s->original,s->morton);
    s->reorder_ms=now_ms()-t;
    printf("G025 step %d | %d connected cells | %d OpenFOAM rows | %d CPU workers max\n",
        s->snapshot->step,NC,s->snapshot->count,s->cap);
    Job job={s->original,s->reference};
    Batch b={&job,1,SCALAR};
    memset(s->reference,0xff,sizeof(Result));
    if(!pool_run(s->pool,1,evaluate_batch,&b) || !verify(s,job,0,SCALAR)) return 0;
    printf("Original scalar Blood vs OpenFOAM PASS | prepare %.0f ms | Morton repack %.0f ms\n",
           s->load_ms,s->reorder_ms);
    return 1;
}

static Op operation(Stage stage) {
    if(stage==LAUNCH||stage==RESIDENT) return SCALAR;
    if(stage==MATRIX) return ASSEMBLE;
    return stage==PIPELINE?BOTH:FUSED;
}
static int sorted_stage(Study *s,Stage stage) {
    return stage==MORTON || ((stage==PIPELINE||stage==MATRIX) && s->sorted);
}
static int compute(Study *s,Stage stage,int width,Job job) {
    Batch b={&job,1,operation(stage)};
    // LEGACY times the identical work as PIPELINE using two fresh dispatches.
    if(stage==LEGACY) {
        b.op=SCALAR;
        if(!launch_run(width,evaluate_batch,&b)) return 0;
        b.op=ASSEMBLE;
    }
    if(stage==LAUNCH||stage==LEGACY) return launch_run(width,evaluate_batch,&b);
    return pool_run(s->pool,width,evaluate_batch,&b);
}
static int one_stage(Study *s,Timing *t,int warm) {
    int ordered=sorted_stage(s,t->stage);
    Job job={ordered?s->morton:s->original,s->scratch};
    if(warm) memset(s->scratch,0xff,sizeof(Result));
    double start=now_ms();
    if(!compute(s,t->stage,t->workers,job)) return 0;
    if(warm) {
        if(t->stage==LEGACY)
            return verify(s,job,0,SCALAR) && verify(s,job,0,ASSEMBLE);
        return verify(s,job,ordered,operation(t->stage));
    }
    t->samples.ms[t->samples.n++]=now_ms()-start;
    return 1;
}
static Timing *find(Study *s,int width,Stage stage) {
    for(int i=0;i<s->tcount;++i)
        if(s->timing[i].stage==stage && s->timing[i].workers==width) return s->timing+i;
    abort();
}
static double middle(Study *s,int width,Stage stage) {
    return median(find(s,width,stage)->samples);
}

static int stages(Study *s,int width,Stage start,Stage end) {
    int first=s->tcount, n=end-start;
    for(int k=0;k<n;++k) {
        Timing *t=&s->timing[s->tcount++];
        t->stage=start+k;
        t->workers=width;
        if(!one_stage(s,t,1)) return 0;
    }
    // Rotate the order to spread cache, frequency and background-load effects.
    for(int r=0;r<s->reps;++r) for(int k=0;k<n;++k) {
        if(!one_stage(s,s->timing+first+(r+k)%n,0)) return 0;
    }
    return 1;
}
static int time_kernels(Study *s) {
    printf("Gradients | median ms | fresh     pool    fused   Morton\n");
    double natural=0,ordered=0;
    int tested=0;
    for(int w=1;w<=s->cap;++w) {
        if(w==5 && s->cap==6) continue;
        if(!stages(s,w,LAUNCH,MATRIX)) return 0;
        printf("%d worker%s             %8.2f %8.2f %8.2f %8.2f\n",w,w==1?" ":"s",
            middle(s,w,LAUNCH),middle(s,w,RESIDENT),middle(s,w,FUSION),middle(s,w,MORTON));
        natural+=middle(s,w,FUSION);
        ordered+=middle(s,w,MORTON);
        ++tested;
    }
    // Require a measurable margin and amortize the remap over 320 replays.
    s->sorted=ordered+tested*s->reorder_ms/320.<.97*natural;
    printf("Using %s order | median ms | assembly   combined   fresh combined\n",
           s->sorted?"Morton":"original");
    for(int w=1;w<=s->cap;++w) {
        if(w==5 && s->cap==6) continue;
        if(!stages(s,w,MATRIX,END)) return 0;
        printf("%d worker%s                        %8.2f   %8.2f     %8.2f\n",w,w==1?" ":"s",
            middle(s,w,MATRIX),middle(s,w,PIPELINE),middle(s,w,LEGACY));
    }
    return 1;
}

static int prepare_jobs(Study *s) {
    Mesh *m=s->sorted?s->morton:s->original;
    free(s->sorted?s->original:s->morton);
    if(s->sorted)s->original=NULL; else s->morton=NULL;
    s->jobs[0]=(Job){m,s->scratch};
    for(int k=1;k<s->cap;++k) {
        Mesh *copy=malloc(sizeof *copy);
        s->jobs[k]=(Job){copy,malloc(sizeof(Result))};
        if(!copy || !s->jobs[k].out) return 0;
        memcpy(copy,m,sizeof *m);
    }
    return 1;
}

static int timed_batch(Study *s,Plan plan,int ready,double *duration) {
    double t=now_ms();
    if(!dispatch(s->pool,plan,s->jobs,ready)) return 0;
    *duration=now_ms()-t;
    return 1;
}
static int verified_batch(Study *s,Plan plan,int ready) {
    for(int k=0;k<ready;++k) memset(s->jobs[k].out,0xff,sizeof(Result));
    if(!dispatch(s->pool,plan,s->jobs,ready)) return 0;
    for(int k=0;k<ready;++k)
        if(!verify(s,s->jobs[k],s->sorted,BOTH)) return 0;
    return 1;
}

// Repeated trials of an identical assignment are noise controls, never a gain.
// Require 5% lower mean batch time and a majority of faster rounds, against
// both fixed controls, before suggesting the trained split.
static const char *decision(const Queue *q) {
    int same=0;
    for(int i=1;i<=2;++i) {
        Plan a=q->plan,b=q[i].plan;
        if(a.active==b.active && a.slots==b.slots) same=1;
    }
    if(same) return "fixed_plan";
    for(int i=1;i<=2;++i) {
        int wins=0;
        for(int j=0;j<q->samples.n;++j)
            wins+=q->samples.ms[j]<q[i].samples.ms[j];
        if(wins*2<=q->samples.n ||
           mean(&q->samples)>.95*mean(&q[i].samples)) return "inconclusive";
    }
    return "faster_in_replay";
}

static int time_queue(Study *s,int ready) {
    Plan options[MAX_PLANS];
    int d=s->depths++, n=candidates(options,ready,s->cap);
    s->depth[d]=ready;
    s->ntrain[d]=n;
    Trial *train=s->train[d];
    if(!verified_batch(s,(Plan){s->cap,ready},ready)) return 0;
    printf("Calibrating %d ready | %d allocations\n",ready,n);
    int rounds=s->full?7:4;
    for(int i=0;i<n;++i) train[i].plan=options[i];
    for(int r=0;r<rounds;++r)
        for(int i=0;i<n;++i) {
            int k=(i+r)%n;
            double t;
            if(!timed_batch(s,options[k],ready,&t)) return 0;
            train[k].cost+=t/rounds;
        }
    Plan chosen=select_plan(train,n);
    if(!chosen.active) return 0;
    Queue *q=s->queue+s->qcount;
    s->qcount+=3;
    q[0].plan=chosen;
    q[1].plan=(Plan){ready,ready};
    q[2].plan=(Plan){s->cap,1};
    for(int k=0;k<3;++k) {q[k].policy=k;q[k].ready=ready;}
    // Independent confirmation with interleaved controls. Never tune on these.
    for(int r=0;r<(s->full?9:6);++r)
        for(int i=0;i<3;++i) {
            Queue *x=q+(i+r)%3;
            double t;
            if(!timed_batch(s,x->plan,ready,&t)) return 0;
            x->samples.ms[x->samples.n++]=t;
        }
    if(!verified_batch(s,chosen,ready)) return 0;
    printf("%d ready | adaptive %d workers / %d slots | mean ms per batch %.2f | one/job %.2f | one slot %.2f | %s\n",
           ready,chosen.active,chosen.slots,mean(&q[0].samples),mean(&q[1].samples),mean(&q[2].samples),decision(q));
    return 1;
}

static int queue_study(Study *s) {
    if(!prepare_jobs(s)) return 0;
    puts("Queue | separate working sets | learning on short batches, then fresh timing samples");
    if(!time_queue(s,1))return 0;
    if(s->cap>=2 && !time_queue(s,2))return 0;
    if(s->cap>2 && !time_queue(s,s->cap))return 0;
    // Reuse the same pool when the queue drains and capacity returns to one job.
    return verified_batch(s,s->queue[0].plan,1);
}

static int write_report(const Study *s,const char *path) {
#if defined(__APPLE__) && defined(__aarch64__)
    const char *host="macOS-arm64";
#elif defined(__linux__) && defined(__x86_64__)
    const char *host="Linux-x86_64";
#else
    const char *host="other";
#endif
    FILE *f=fopen(path,"wx");
    if(!f) { perror(path);return 0; }
    fprintf(f,"{\n \"test\":\"Osprey M5.21.6\",\"status\":\"PASS\",\"host\":\"%s\","
              "\"mode\":\"%s\",\"cap\":%d,\"blood\":\"0.0.28\",\"precision\":\"FP64\",\n"
              " \"step\":%d,\"cells\":%d,\"refs\":%d,\"directed_faces\":%d,"
              "\"peak_mib\":%.2f,\"load_ms\":%.3f,\"reorder_ms\":%.3f,\n"
              " \"layout\":\"%s\",\"max_abs\":%.12g,\"l2\":[",
         host,s->full?"full":"quick",s->cap,s->snapshot->step,NC,s->snapshot->count,ND,
         peak_mib(),s->load_ms,s->reorder_ms,s->sorted?"morton":"original",s->abs_error);
    for(int k=0;k<7;++k) fprintf(f,"%s%.12g",k?",":"",s->errors[k]);
    fputs("],\n \"timings\":[",f);
    for(int i=0;i<s->tcount;++i) {
        const Timing *x=s->timing+i;
        fprintf(f,"%s\n  {\"name\":\"%s\",\"workers\":%d,\"ms\":",i?",":"",names[x->stage],x->workers);
        write_samples(f,&x->samples);
        fputc('}',f);
    }
    fputs("],\n \"training\":[",f);
    for(int i=0;i<s->depths;++i) for(int j=0;j<s->ntrain[i];++j){
        const Trial *t=&s->train[i][j];
        fprintf(f,"%s\n  {\"ready\":%d,\"workers\":%d,\"slots\":%d,\"mean_ms\":%.6f}",
                (i||j)?",":"",s->depth[i],t->plan.active,t->plan.slots,t->cost);
    }
    fputs("],\n \"decisions\":[",f);
    for(int i=0;i<s->qcount;i+=3)
        fprintf(f,"%s{\"ready\":%d,\"status\":\"%s\"}",i?",":"",s->queue[i].ready,decision(s->queue+i));
    fputs("],\n \"queue\":[",f);
    for(int i=0;i<s->qcount;++i){
        const Queue *x=s->queue+i;
        fprintf(f,"%s\n  {\"ready\":%d,\"policy\":\"%s\",\"workers\":%d,\"slots\":%d,\"ms\":",
            i?",":"",x->ready,policies[x->policy],x->plan.active,x->plan.slots);
        write_samples(f,&x->samples);
        fputc('}',f);
    }
    fputs("]\n}\n",f);
    int ok=!ferror(f);
    return fclose(f)==0 && ok;
}
static void cleanup(Study *s) {
    pool_destroy(s->pool);
    for(int k=1;k<s->cap;++k) {
        free((void *)s->jobs[k].mesh);
        free(s->jobs[k].out);
    }
    free(s->original); free(s->morton); free(s->scratch); free(s->reference); free(s->snapshot);
}
int main(int argc,char **argv) {
    if(argc!=5 || (strcmp(argv[1],"quick") && strcmp(argv[1],"full")) ||
       strlen(argv[2])!=1 || argv[2][0]<'1' || argv[2][0]>'6') {
        fprintf(stderr,"Usage: benchmark quick|full 1..6 fixture.bin report.json\n");
        return 2;
    }
    setvbuf(stdout,NULL,_IOLBF,0);
    Study s={0};
    s.cap=argv[2][0]-'0';
    s.full=!strcmp(argv[1],"full");
    s.reps=s.full?16:8;
    const char *stage="loading geometry or checking the serial reference";
    int success=0;
    if(!setup(&s,argv[3]))goto done;
    stage="verifying and timing kernels";
    if(!time_kernels(&s))goto done;
    stage="testing adaptive scheduling";
    if(!queue_study(&s))goto done;
    stage="saving the JSON report";
    if(!write_report(&s,argv[4]))goto done;
    printf("PASS | maximum absolute error %.3g | peak process %.1f MiB\n",s.abs_error,peak_mib());
    success=1;
done:
    if(!success)fprintf(stderr,"HOLD while %s. No validated result.\n",stage);
    cleanup(&s);
    return success?0:1;
}
