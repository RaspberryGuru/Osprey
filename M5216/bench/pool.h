#ifndef OSPREY_POOL_H
#define OSPREY_POOL_H

typedef struct Pool Pool;
typedef int (*Task)(void *ctx, int index, int count);

/* Capacity and active count include the caller at index zero (1..6).
 * One producer runs batches synchronously and destroys the idle pool.
 * Tasks own disjoint outputs, must return normally, and must not wait on
 * other tasks. The context is borrowed until the call returns.
 * A batch succeeds only if every active task returned 1. */
Pool *pool_create(int capacity);
int pool_run(Pool *pool, int active, Task task, void *ctx);
void pool_destroy(Pool *pool);

/* Control measurement with fresh threads for every batch. */
int launch_run(int active, Task task, void *ctx);

#endif
