/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
static const char LIMIT[] = {
#embed "limit.txt"
};

int choose(int x)
{
    if (x >= LIMIT[0] - '0')
        return (1);
    return (0);
}
