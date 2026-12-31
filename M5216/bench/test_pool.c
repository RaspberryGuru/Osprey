#include "pool.h"
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "Check failed at line %d: %s\n", __LINE__, #expr); \
    exit(1); \
} } while (0)

typedef struct {
    pthread_t caller;
    pthread_t *identity;
    int count, fail_mask, round;
    atomic_int visits[6];
    int output[6];
} Batch;

static int record(void *ctx, int index, int count) {
    Batch *b = ctx;
    CHECK(count == b->count && index >= 0 && index < count);
    CHECK(!!pthread_equal(pthread_self(), b->caller) == (index == 0));
    CHECK(atomic_fetch_add(&b->visits[index], 1) == 0);
    if (b->identity) {
        if (b->round == 0) b->identity[index] = pthread_self();
        else CHECK(pthread_equal(pthread_self(), b->identity[index]));
    }
    if (index == b->round % count) sched_yield();
    b->output[index] = (b->round + 1) * 10 + index;
    return !(b->fail_mask & (1 << index));
}

static int alternate(void *ctx, int index, int count) {
    int ok = record(ctx, index, count);
    Batch *b = ctx;
    b->output[index] *= -1;
    return ok;
}

static void check_batch(Pool *p, int active, int mask, int round, pthread_t *ids) {
    Batch b = {.caller = pthread_self(), .identity = ids,
               .count = active, .fail_mask = mask, .round = round};
    for (int i = 0; i < 6; ++i) atomic_init(&b.visits[i], 0);
    Task task = (round & 1) ? alternate : record;
    int ok = p ? pool_run(p, active, task, &b) : launch_run(active, task, &b);
    CHECK(ok == (mask == 0));
    for (int i = 0; i < 6; ++i) {
        int expected = i < active ? (round + 1) * 10 + i : 0;
        CHECK(atomic_load(&b.visits[i]) == (i < active));
        CHECK(b.output[i] == ((round & 1) ? -expected : expected));
    }
}

static int empty(void *ctx, int index, int count) {
    return !ctx && index >= 0 && index < count;
}

static void check_invalid(void) {
    int invalid[] = {INT_MIN, -1, 0, 7, INT_MAX};
    pool_destroy(NULL);
    CHECK(!pool_run(NULL, 1, empty, NULL));
    Pool *p = pool_create(6);
    CHECK(p && !pool_run(p, 1, NULL, NULL) && !launch_run(1, NULL, NULL));
    for (size_t i = 0; i < sizeof invalid / sizeof *invalid; ++i) {
        CHECK(!pool_create(invalid[i]));
        CHECK(!pool_run(p, invalid[i], empty, NULL));
        CHECK(!launch_run(invalid[i], empty, NULL));
    }
    CHECK(pool_run(p, 6, empty, NULL) && launch_run(6, empty, NULL));
    pool_destroy(p);
}

static void stress(int capacity) {
    Pool *p = pool_create(capacity);
    CHECK(p && !pool_run(p, capacity + 1, empty, NULL));
    pthread_t ids[6];
    check_batch(p, capacity, 0, 0, ids);
    int round = 1;
    for (int n = 1; n <= capacity; ++n) {
        for (int mask = 0; mask < (1 << n); ++mask) {
            check_batch(p, n, mask, round, ids);
            if (capacity == 6) check_batch(NULL, n, mask, round, NULL);
            ++round;
        }
    }
    unsigned seed = (unsigned)capacity;
    for (int i = 0; i < 3000; ++i) {
        seed = seed * 1664525u + 1013904223u;
        int n = 1 + (int)((seed >> 8) % (unsigned)capacity);
        check_batch(p, n, (i % 3) ? 0 : 1 << (i % n), round++, ids);
    }
    pool_destroy(p);
}

int main(void) {
    check_invalid();
    for (int n = 1; n <= 6; ++n) stress(n);
    for (int i = 0; i < 60; ++i) {
        Pool *p = pool_create(1 + i % 6);
        CHECK(p);
        pool_destroy(p);
    }
    puts("Pool checks passed for all widths, failure masks, 18000 adaptive batches and teardown.");
    return 0;
}
