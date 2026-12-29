/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <string.h>

#include "sweep.h"
#include "take.h"

int main(int count, char **words)
{
    bool one = count > 1 && !strcmp(words[1], "one");
    bool taken = false;
    unsigned at = 0;

    do {
        at++;
        sweep_refuse("malloc", at);
        taken = one ? take_one() : take_two();
        if (sweep_is_refused())
            printf("malloc %u refused: %s\n", at, taken ? "taken" : "nothing taken");
    } while (sweep_is_refused());
    printf("%u refused calls, then %s\n", at - 1, taken ? "taken" : "nothing taken");
    return (0);
}
