# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules has what a check of each language must know about the text of C.

ENVIRONMENT  Each function that reads a variable of the environment, whatever
             its argument is, since a program can compute the name.
PASCAL       None: the files and their folders have names in snake_case.
"""
import re

ENVIRONMENT = re.compile(r'\b(?:secure_getenv|_?w?getenv(?:_s)?|_?w?dupenv_s|GetEnvironment(?:Variable|Strings)[AW]?'
                         r'|ExpandEnvironmentStrings[AW]?|_{0,2}w?environ)\b')
PASCAL = None
