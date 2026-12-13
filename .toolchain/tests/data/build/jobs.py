# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys

sys.path.insert(0, sys.argv[1])
import shared

print(shared.jobs_of({}, int(sys.argv[2])))
