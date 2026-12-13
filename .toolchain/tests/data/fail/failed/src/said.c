/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "failed.h"

int said(const char *text, int status)
{
    say("%s\n", text);
    return (status);
}
