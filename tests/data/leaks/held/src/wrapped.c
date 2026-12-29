/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#if defined(__STDC_VERSION__)
    #include <stdlib.h>

    #include "pool.h"

void *wrapped_take(void)
{
    return (malloc(4));
}
#endif
