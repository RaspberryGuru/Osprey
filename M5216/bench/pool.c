#include "pool.h"
#include <pthread.h>
#include <stdlib.h>

enum { LIMIT = 6 };

typedef struct {
    Pool *pool;
    pthread_t thread;
    pthread_cond_t ready;
    int index, pending;
} Worker;

struct Pool {
    pthread_mutex_t lock;
    pthread_cond_t done;
    Worker workers[LIMIT];
    int capacity, stopping;
    int active, remaining, ok;
    Task task;
    void *ctx;
};

static void join_thread(pthread_t thread) {
    /* A broken join would make it unsafe to release borrowed storage. */
    if (pthread_join(thread, NULL) != 0) abort();
}

static void *work(void *arg) {
    Worker *w = arg;
    Pool *p = w->pool;
    pthread_mutex_lock(&p->lock);
    for (;;) {
        while (!w->pending && !p->stopping)
            pthread_cond_wait(&w->ready, &p->lock);
        if (p->stopping) break;
        w->pending = 0;
        Task task = p->task;
        void *ctx = p->ctx;
        int count = p->active;
        pthread_mutex_unlock(&p->lock);

        int ok = task(ctx, w->index, count);
        pthread_mutex_lock(&p->lock);
        if (ok != 1) p->ok = 0;
        if (--p->remaining == 0) pthread_cond_signal(&p->done);
    }
    pthread_mutex_unlock(&p->lock);
    return NULL;
}

static int add_worker(Pool *p) {
    Worker *w = &p->workers[p->capacity];
    w->index = p->capacity;
    w->pool = p;
    if (pthread_cond_init(&w->ready, NULL) != 0) return 0;
    if (pthread_create(&w->thread, NULL, work, w) != 0) {
        pthread_cond_destroy(&w->ready);
        return 0;
    }
    ++p->capacity;
    return 1;
}

Pool *pool_create(int capacity) {
    if (capacity < 1 || capacity > LIMIT) return NULL;
    Pool *p = calloc(1, sizeof *p);
    if (!p) return NULL;
    if (pthread_mutex_init(&p->lock, NULL) != 0) {
        free(p);
        return NULL;
    }
    if (pthread_cond_init(&p->done, NULL) != 0) {
        pthread_mutex_destroy(&p->lock);
        free(p);
        return NULL;
    }
    p->capacity = 1;
    while (p->capacity < capacity) {
        if (!add_worker(p)) {
            pool_destroy(p);
            return NULL;
        }
    }
    return p;
}

int pool_run(Pool *p, int active, Task task, void *ctx) {
    if (!p || !task || active < 1 || active > p->capacity) return 0;
    if (active == 1) return task(ctx, 0, 1) == 1;

    pthread_mutex_lock(&p->lock);
    p->task = task;
    p->ctx = ctx;
    p->active = active;
    p->remaining = active - 1;
    p->ok = 1;
    /* Each worker has a private predicate so idle threads stay asleep. */
    for (int i = 1; i < active; ++i) {
        p->workers[i].pending = 1;
        pthread_cond_signal(&p->workers[i].ready);
    }
    pthread_mutex_unlock(&p->lock);

    int ok = task(ctx, 0, active);
    pthread_mutex_lock(&p->lock);
    while (p->remaining) pthread_cond_wait(&p->done, &p->lock);
    ok = ok == 1 && p->ok;
    pthread_mutex_unlock(&p->lock);
    return ok;
}

void pool_destroy(Pool *p) {
    if (!p) return;
    pthread_mutex_lock(&p->lock);
    p->stopping = 1;
    for (int i = 1; i < p->capacity; ++i)
        pthread_cond_signal(&p->workers[i].ready);
    pthread_mutex_unlock(&p->lock);
    for (int i = 1; i < p->capacity; ++i) {
        join_thread(p->workers[i].thread);
        pthread_cond_destroy(&p->workers[i].ready);
    }
    pthread_cond_destroy(&p->done);
    pthread_mutex_destroy(&p->lock);
    free(p);
}

typedef struct {
    Task task;
    void *ctx;
    int index, count, ok;
} Launch;

static void *run_once(void *arg) {
    Launch *job = arg;
    job->ok = job->task(job->ctx, job->index, job->count);
    return NULL;
}

int launch_run(int active, Task task, void *ctx) {
    if (!task || active < 1 || active > LIMIT) return 0;
    pthread_t threads[LIMIT];
    Launch jobs[LIMIT];
    int started = 0;
    for (int i = 1; i < active; ++i) {
        jobs[i] = (Launch){task, ctx, i, active, 0};
        if (pthread_create(&threads[i], NULL, run_once, &jobs[i]) != 0) break;
        ++started;
    }
    int ok = started == active - 1 && task(ctx, 0, active) == 1;
    for (int i = 1; i <= started; ++i) {
        join_thread(threads[i]);
        if (jobs[i].ok != 1) ok = 0;
    }
    return ok;
}
