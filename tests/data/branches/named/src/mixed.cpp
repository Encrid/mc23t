/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "sign.h"

int main(int argc, char **)
{
    printf("mixed sign %d\n", get_sign(argc - 1));
    return (0);
}
