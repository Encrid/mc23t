/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "started.h"

int start_one(start_fn_t start, void *arg)
{
    return ((int)start(arg));
}

int start_two(void *(*start)(void *arg), void *arg)
{
    return (start(arg) != nullptr);
}
