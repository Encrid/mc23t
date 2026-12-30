# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules has the calls of .NET and the form of a name in C#.

ENVIRONMENT  The variables of a new child are those of the test, so a read of
             them counts too. A value that is set for a child is no read.
PASCAL       The form of a name: PascalCase.
NAMED        The files with that form: the code, and what .NET keeps beside it.
"""
import re

ENVIRONMENT = re.compile(r'\b(?:GetEnvironmentVariable[sAW]?|ExpandEnvironmentVariables|AddEnvironmentVariables)\b'
                         r'|\.\s*Environment(?:Variables)?\s*(?:\[[^\]]*\](?!\s*=(?!=))'
                         r'|\.\s*(?:TryGetValue|ContainsKey)\b)')
PASCAL = re.compile(r'[A-Z][A-Za-z0-9]*(?:\.razor)?\.(?:cs|razor|scss|config)')
NAMED = ('.cs', '.razor', '.scss', '.config')
