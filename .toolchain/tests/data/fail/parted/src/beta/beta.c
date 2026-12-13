/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    char *block = malloc(8);

    if (!block)
        return (printf("no memory\n") < 0);
    free(block);
    return (printf("made\n") < 0);
}
