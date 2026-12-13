/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "pointed.h"

static int doubled(int base)
{
    return (base * 2);
}

take_value_t take_value = doubled;
