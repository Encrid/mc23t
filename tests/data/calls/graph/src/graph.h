#ifndef GRAPH_H
    #define GRAPH_H

    #include <stddef.h>

[[nodiscard]] int *make_pool(size_t count);
[[nodiscard]] int walk(int depth);
[[nodiscard]] int is_even(int n);
[[nodiscard]] int is_odd(int n);
[[nodiscard]] int *grow(int *pool, size_t count);
[[nodiscard]] int refill(size_t count);
[[nodiscard]] int jump(int depth);

#endif
