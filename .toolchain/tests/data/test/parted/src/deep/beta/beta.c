/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <stdlib.h>

int main(int count, [[maybe_unused]] char **words)
{
    if (count > 1)
        return (printf("beta words\n") < 0);
    printf("beta\n");
    return (malloc(4) == nullptr);
}
