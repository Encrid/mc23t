/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

static const char WORD[] = {
#embed "word.txt"
    , 0
};

int main(void)
{
    printf("%s", WORD);
    return (0);
}
