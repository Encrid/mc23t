/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "side.h"

int main(void)
{
    free(malloc(side()));
    return (0);
}
