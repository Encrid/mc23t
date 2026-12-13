#include <stdio.h>

[[nodiscard]] static int first_of(int *values)
{
    int first = *values;

    return (first);
}

int main(void)
{
    static int VALUES[] = {1, 2};

    printf("%d\n", first_of(VALUES));
    return (0);
}
