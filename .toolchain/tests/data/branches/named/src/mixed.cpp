/*
** Copyright (C) 2026 Enkrid
**
** Under the GNU Affero General Public License, version 3 only: see license.
*/
#include <cstdio>

#include "sign.h"

int main(int argc, char **)
{
    std::printf("mixed sign %d\n", get_sign(argc - 1));
    return (0);
}
