# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules has what a check of each language must know about the text of C.

ENVIRONMENT  Each function that reads a variable of the environment, whatever
             its argument is, since a program can compute the name.
MAIN         The third argument of main gives all variables. A main stands at
             the start of its line, so a call or a method of a class is none.
             A comma in a comment starts no argument.
PASCAL       None: the files and their folders have names in snake_case.
"""
import re

ARGUMENT = r'(?>/\*[\s\S]*?\*/|//[^\n]*|[^(),/]|\([^()]*\))*+'
MAIN = r'^(?:(?!return\b|else\b)[\w\[\]"]+\s+){1,4}(?:_t|w)?main\s*\((?:' + ARGUMENT + ',){2}' + ARGUMENT
ENVIRONMENT = re.compile(r'\b(?:secure_getenv|_?w?getenv(?:_s)?|_?w?dupenv_s|GetEnvironment(?:Variable|Strings)[AW]?'
                         r'|ExpandEnvironmentStrings[AW]?|(?:_{0,2}|_get_|__p__)w?environ)\b|' + MAIN, re.M)
PASCAL = None
