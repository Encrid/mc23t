#include <stdlib.h>

#include "graph.h"

int *make_pool(size_t count)
{
    return (calloc(count, sizeof(int)));
}

int main(void)
{
    int *pool = make_pool(4);

    if (!pool)
        return (1);
    pool[0] = walk(3) + is_even(4) + refill(2);
    return (pool[0] > 100);
}
