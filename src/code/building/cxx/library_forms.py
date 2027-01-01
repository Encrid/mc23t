# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""library_forms gives an artifact the library of C++ if its sources include a
C++ library of others. No setting states it. Each other source of C++ has no
header of the library of C++, so nobody can include one by accident.

FOREIGN        The signs of C++ in a header. A header of C has no such word,
               since C++ could not include it.
APART          A text and a directive. They are no code.
is_outside     A file out of the project, or in a folder of others.
folder_flag    A folder of others is a system folder, with no warnings.
uses_library   Follows the includes of a source, through the headers of others
               too.
linked_with    A program needs the library of C++ also for an archive that it
               links. The archives of the project with sources of C++ are the
               only ones that can ask for it.
library_forms  The variables that differ. Without a library there is none. The
               type information stays on beside a library, since the library
               can ask an object of ours for its type. If the library has none
               itself, the link on Linux fails, and the artifact states
               -fno-rtti. On Windows such a link is good.
check_information  With -fno-rtti, a library that asks for a type reads memory
               that is no type, and the program ends. So the link stops first.
"""
import functools
import re
from pathlib import Path

from building.project_parts import artifacts, is_kind
from core.files import files
from core.report import die
from core.variables import expanded
from syntax.c.included_files import COMMENT, INCLUDE, full

FOREIGN = re.compile(rb'\b(?:class|template|typename|namespace|using|virtual|operator|friend|public|private|protected'
                     rb'|explicit|mutable|new|delete|this|throw|try|catch|noexcept|decltype|consteval|constinit|concept'
                     rb'|requires|\w+_cast)\b|\w[ \t]+&&?\w+[ \t]*[,)]|\w&&?[ \t]+\w+[ \t]*[,)]|\bstruct\s+\w+\s*:')
APART = re.compile(rb'"(?:\\.|[^"\\\n])*"|^[ \t]*#(?:[^\n\\]|\\.|\\\r?\n)*', re.M)
FORM, ASKS = '.cxx', (b'__dynamic_cast', b'__cxa_bad_typeid')
KEPT = {}


def is_outside(path, values):
    root = full(values['root'])
    return not path.is_relative_to(root) or path.is_relative_to(root / 'third_party') \
        or path.is_relative_to(full(root / values['build']) / 'third_party')


def folder_flag(folder, artifact, values):
    outside = artifact['kind'].endswith(FORM) and is_outside(full(Path(values['root']) / folder), values)
    return '-isystem' if outside else '-I'


@functools.cache
def read_once(path):
    text = COMMENT.sub(lambda match: match.group(1) or b' ', path.read_bytes())
    names = [name.decode('utf-8', 'replace') for _, name in INCLUDE.findall(text) if name]
    return bool(FOREIGN.search(APART.sub(b' ', text))), names


def uses_library(values, sources, folders):
    root = Path(values['root'])
    seen, waiting, places = set(), [full(root / source) for source in sources], [full(root / one) for one in folders]
    while waiting:
        path = waiting.pop()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        foreign, names = read_once(path)
        if foreign and is_outside(path, values):
            return True
        for name in names:
            waiting += [full(place / name) for place in [path.parent] + places if (place / name).is_file()][:1]
    return False


def own_archives(config):
    if id(config) not in KEPT:
        KEPT[id(config)] = config, [row for row in artifacts(config)
                                    if is_kind(row, 'archive') and row['kind'].endswith(FORM)]
    return KEPT[id(config)][1]


def linked_with(config, values, artifact, mine, output_of):
    links = {full(Path(values['root']) / path) for key in ('link', 'archives')
             for path in expanded(artifact.get(key, []), mine)}
    return [row for row in (own_archives(config) if links else [])
            if full(Path(values['root']) / output_of(config, values, row)[1]) in links]


def own_form(values, artifact, mine):
    sources = [path for one in expanded(artifact['sources'], mine)
               for path in ([one] if Path(one).is_absolute() else files(Path(values['root']), [one]))]
    folders = expanded(artifact.get('include', []), mine)
    typeless = [mine['name']] if '-fno-rtti' in expanded(artifact.get('flags', []), mine) else []
    if artifact['kind'].endswith(FORM) and uses_library(values, sources, folders):
        return {'cxx_linked': ['-lc++'], 'typeless': typeless}
    return {}


def library_forms(config, values, artifact, mine, output_of):
    own, left, found = own_form(values, artifact, mine), [(artifact, mine, (artifact['name'],))], []
    if own:
        return {'cxx_alone': [], **own}
    while left:
        *user, above = left.pop()
        for row in linked_with(config, values, *user, output_of):
            if row['name'] in above:
                die('the archives link each other in a circle: %s' % ' '.join((*above, row['name'])))
            its = output_of(config, values, row)[0]
            form = own_form(values, row, its)
            found += [form] if form else []
            left += [] if form else [(row, its, (*above, row['name']))]
    return {'cxx_linked': ['-lc++'], 'typeless': [name for one in found for name in one['typeless']]} if found else {}


def check_information(mine):
    for name in mine.get('typeless', []):
        texts = {path: Path(path).read_bytes() for path in mine['link'] + mine['archives']}
        asks = [path for path, text in texts.items() if any(word in text for word in ASKS)]
        if asks:
            die('%s asks an object for its type, and %s has no type information: take -fno-rtti out of its flags'
                % (Path(asks[0]).name, name))
