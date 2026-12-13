/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "greet.h"
#include "extra.h"
#include "outside.h"

int main(void)
{
    return ((greeting() == nullptr) + (outside() == nullptr) + EXTRA_STATUS);
}
