# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import rule_front
from rule_base import drawn, early, forced_lines, report, tried

import digests

RULE = 'the deliverable'
B = 'build'
CUTS = {'no-leave': (B, '        del kit[leave]', '        pass'),
        'no-proof-link': (B, "\n                + expanded(config['package'].get('link', []), values)}", '}'),
        'no-proof-include': (B, "    includes += expanded(config['package'].get('include', []), values)",
                             '    includes += []'),
        'no-proof-subs': (B, "includes += sorted(sub.as_posix() for sub in included.rglob('*') if sub.is_dir())",
                          'includes += []'),
        'compose-into': (B, 'kit[(Path(into) / name).as_posix()] = start / name', 'kit[name] = start / name'),
        'compose-from': (B, "start, into = located(table.get('from', ''), values), expand(",
                         "start, into = Path(values['root']), expand("),
        'no-readme': (B, "        kit['readme.md'] = root / config['readme']", '        pass'),
        'part-third-party': (B, "third_party=table['third_party'],", "third_party=config.get('third_party', ['*']),"),
        'no-views': (B, "    return [viewed(config, part) for part in parts or config.get('parts', {})] or [config]",
                     '    return [config]'),
        'part-view-artifacts': (B, 'return dict(parts_config(config, {part}), project=',
                                   'return dict(config, project='),
        'no-mode': (B, '    path.chmod(stat.S_IMODE(source.stat().st_mode) | stat.S_IWUSR)', '    pass'),
        'no-beside': (B, '            copy_file(output.parent / file.name, file)', '            pass'),
        'no-leak': (B, "            if form.encode('utf-8') in data:", '            if False:'),
        'leak-build': (B, "folders = {Path(values['root']).resolve(), Path(values['build']).resolve()}",
                       "folders = {Path(values['root']).resolve()}"),
        'join-folder': (B, "copy = zipfile.ZipInfo('%s/%s' % (each, member.filename), member.date_time)",
                        'copy = zipfile.ZipInfo(member.filename, member.date_time)'),
        'join-mode': (B, '                        copy.external_attr = member.external_attr',
                         '                        pass'),
        'join-missing': (B, "            die('%s is not there: pack %s for %s first'",
                            "            print('%s is not there: pack %s for %s first'"),
        'join-every': (B, '    for part in args.part or []:',
                       "    for part in args.part or list(config.get('parts', {})):")}
PARTS = {'no-leak': 'leak', 'leak-build': 'leak', 'join-folder': 'join', 'join-mode': 'join', 'join-missing': 'join',
         'join-every': 'join'}
KINDS = ('views', 'pack', 'proof', 'leave', 'compose-into', 'third-party', 'part-views', 'beside', 'join-all',
         'join-missing', 'join-none', 'leak-root', 'leak-build', 'leak-clean')


def views_case(shared, build, root, work):
    def case(draw, name):
        config, args = rule_front.project_of(draw)
        args += ['--leave', 'LICENSES/AGPL-3.0-only.txt'] if next(draw) % 3 == 0 else []
        args += ['--pack'] if '--pack' not in args and next(draw) % 2 else []
        digests.seen(config, args)
        found = rule_front.built_faults(shared, build, config, args, 'main', root, (work / name).resolve())
        return found, rule_front.deliver_kinds(config, args)
    return case


def cases(shared, build, root, work):
    return {'views': views_case(shared, build, root, work),
            'join': lambda draw, name: rule_front.join_case(shared, build, draw, root, (work / name).resolve()),
            'leak': lambda draw, name: rule_front.leak_case(build, draw, (work / name).resolve())}


def checked(shared, build, seeds, work, mode):
    root = rule_front.setup(work)
    every, faults, reach, count = cases(shared, build, root, work), {}, {}, 0
    part = PARTS.get(mode, 'views' if mode != 'kept' else None)
    forced = {kind: place for kind, place in FORCED.items() if part in (None, place[0])}
    lines, kinds_of = forced_lines(every, forced), [kind for kind in KINDS if kind in forced]
    stop = early(RULE, mode, lines, kinds_of, len(forced))
    if stop:
        return stop
    given = []
    digests.fresh()
    for seed in seeds:
        draw = drawn(seed)
        for name in ('views', 'views', 'join', 'leak'):
            if part in (None, name):
                count += 1
                found, kinds = tried(every[name], draw, 'd%d' % count)
                faults.setdefault(seed, []).extend(found)
                for kind in kinds:
                    reach[kind] = reach.get(kind, 0) + 1
        given.append(digests.taken(work.resolve()))
    return report(RULE, seeds, faults, lines, reach, kinds_of, len(forced), given)


FORCED = {'views': ('views', 1000), 'pack': ('views', 1000), 'proof': ('views', 1003), 'leave': ('views', 1000),
          'compose-into': ('views', 1000), 'third-party': ('views', 1000), 'part-views': ('views', 1001),
          'beside': ('views', 1000), 'join-all': ('join', 1002), 'join-missing': ('join', 1000),
          'join-none': ('join', 1001), 'leak-root': ('leak', 1001), 'leak-build': ('leak', 1000),
          'leak-clean': ('leak', 1000)}
