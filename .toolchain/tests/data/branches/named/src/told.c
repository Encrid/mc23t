/*
** Copyright (C) 2026 Enkrid
**
** Under the GNU Affero General Public License, version 3 only: see license.
*/
#include <stdio.h>
#include <stdlib.h>

#include "sign.h"

static void tell(int value)
{
    printf("sign %d\n", get_sign(value));
}

int main(int argc, char **argv)
{
    tell(argc > 1 ? atoi(argv[1]) : 0);
    return (0);
}
