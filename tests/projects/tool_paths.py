# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_paths lets a program of the tests import the tests and the tools. It must
be the first import of ours in that program.
"""
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(HOME / one) for one in ('tests', 'src/code')]
