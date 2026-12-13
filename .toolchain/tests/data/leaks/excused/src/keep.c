/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <stdlib.h>

int main(int count, [[maybe_unused]] char **words)
{
    printf("%s\n", count > 1 ? "freed" : "kept");
    if (count > 1)
        return (0);
    return (malloc(4) == nullptr);
}
