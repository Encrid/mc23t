/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

static const char WORD[] = {
#embed "word.txt"
};

int main(int argc, char **argv)
{
    if (argc > 1)
        printf("%s\n", argv[1]);
    else
        printf("%.*s", (int)sizeof(WORD), WORD);
    return (0);
}
