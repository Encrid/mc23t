#include <setjmp.h>
#include <stdlib.h>

#include "graph.h"

int walk(int depth)
{
    if (depth <= 0)
        return (0);
    return (walk(depth - 1) + 1);
}

int is_even(int n)
{
    return (n == 0 ? 1 : is_odd(n - 1));
}

int is_odd(int n)
{
    return (n == 0 ? 0 : is_even(n - 1));
}

int *grow(int *pool, size_t count)
{
    return (realloc(pool, count * sizeof(int)));
}

int refill(size_t count)
{
    int *pool = make_pool(count);

    free(pool);
    return (pool != nullptr);
}

int jump(int depth)
{
    static jmp_buf back;

    if (setjmp(back))
        return (depth);
    longjmp(back, 1);
}
