/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

int main(int count, [[maybe_unused]] char **words)
{
    if (count > 1)
        return (printf("alpha words\n") < 0);
    return (printf("alpha\n") < 0);
}
