/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>
#include <string.h>

int main(int count, char **words)
{
    if (count > 1 && !strcmp(words[1], "exit"))
        _Exit(1);
    if (count > 1)
        abort();
    return (0);
}
