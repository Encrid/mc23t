# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules has the calls of .NET and the form of a name in C#.

PASCAL  The form of a name: PascalCase.
NAMED   The files with that form: the code, and what .NET keeps beside it.
"""
import re

ENVIRONMENT = re.compile(r'\b(?:GetEnvironmentVariables?|ExpandEnvironmentVariables)\b')
PASCAL = re.compile(r'[A-Z][A-Za-z0-9]*(?:\.razor)?\.(?:cs|razor|scss|config)')
NAMED = ('.cs', '.razor', '.scss', '.config')
