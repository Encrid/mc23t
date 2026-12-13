#include <stdio.h>

[[nodiscard]] static int first_of(const int *values)
{
    return (values[0]);
}

int main(int count, char **words)
{
    const int *none = nullptr;

    (void)words;
    if (count > 5)
        return (first_of(none));
    return (0);
}
