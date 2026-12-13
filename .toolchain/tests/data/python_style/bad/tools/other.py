# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
from pathlib import Path


def reader(place):
    return Path(place).read_text(encoding='utf-8')
