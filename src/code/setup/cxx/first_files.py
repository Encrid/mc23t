# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""first_files is the program that `new` writes for C++, and the words that a case
runs it with. The build has no headers of the C++ library, so it reads stdio.h.
"""
SOURCE = 'src/main.cpp'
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
