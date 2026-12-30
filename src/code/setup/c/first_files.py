# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""first_files has the first source of a new project in C, and how a case runs
its program.
"""
SOURCE = 'src/main.c'
RUN = ('{out}/{name}{exe}',)
TEXT = '''/*
** SPDX-FileCopyrightText: {year} {holder}
**
** SPDX-License-Identifier: {license}
*/

/*
{bar}

main writes the name of the project.

{bar}
*/

#include <stdio.h>

int main(void)
{{
    return (printf("{name}\\n") < 0);
}}
'''
