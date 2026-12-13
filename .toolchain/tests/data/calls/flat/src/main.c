#include <stdio.h>

[[nodiscard]] static int sum_of(const int *values, int count)
{
    int sum = 0;

    for (int i = 0; i < count; i++)
        sum += values[i];
    return (sum);
}

int main(void)
{
    static const int VALUES[] = {1, 2, 3};

    printf("%d\n", sum_of(VALUES, 3));
    return (0);
}
