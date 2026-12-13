/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <cstdio>

#include "sign.h"

int main(int argc, char **)
{
    std::printf("mixed sign %d\n", get_sign(argc - 1));
    return (0);
}
