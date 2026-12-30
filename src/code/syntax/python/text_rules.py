# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules has the names of Python that a check of each language looks for.

ENVIRONMENT  A copy of all variables for a child is no read.
"""
import re

ENVIRONMENT = re.compile(r'\b(?:getenvb?\b|environb?\s*(?:\.\s*(?:get|setdefault|pop)\b|\[[^\]]*\](?!\s*=(?!=))))'
                         r'|\bin\s+(?:os\.)?environb?\b')
PASCAL = None
