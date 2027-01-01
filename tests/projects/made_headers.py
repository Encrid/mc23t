# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""made_headers gives a drawn project a header that its build makes.

started_made  It gives the project 1 more program in C, with a made header.
with_made     It changes the text of the header, so its program is old then.
"""
import dataclasses

from projects.small_projects import draw_program


def started_made(draw, project):
    program = dataclasses.replace(draw_program(draw, 'c', False), made=True)
    return project.changed(programs=(*project.programs, program))


def with_made(draw, project):
    return project.changed(programs=tuple(
        dataclasses.replace(one, number=3000 + draw.below(1000)) if one.made else one for one in project.programs))
