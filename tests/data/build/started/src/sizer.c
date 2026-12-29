/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <sys/stat.h>

int main(int count, char **words)
{
    struct stat about;

    if (count < 2 || stat(words[1], &about) != 0)
        return (1);
    return (0);
}
