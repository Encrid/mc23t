# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import rule_front
from rule_base import drawn, early, forced_lines, report, tried

import digests

RULE = 'the graph'
B = 'build'
CUTS = {'tests-built': (B, 'config, values, built = build(args, tests=False)',
                        'config, values, built = build(args, tests=True)'),
        'no-rank': (B, "return sorted(found, key=lambda artifact: rank.get(artifact.get('part'), 0))", 'return found'),
        'no-needed': (B, "            waiting += part_table(config, part)['uses']",
                         '            part_table(config, part)'),
        'no-part-filter': (B, '(parts_config(config, needed(config, args.part)) if args.part else config), values',
                           'config, values'),
        'no-made-link': (B, "args += [arg('made', makers[path]) if path in makers else arg('file', path.as_posix())",
                         "args += [arg('file', path.as_posix())"),
        'inputs-not-folder': (B, "    args += [arg('folder', maker) for maker in inputs]", '    args += []'),
        'sources-as-files': (B, "args += [arg('input', Path(root / item).as_posix()) for item in read_files]",
                             "args += [arg('file', Path(root / item).as_posix()) for item in read_files]"),
        'no-deps': (B, "('deps', 'deps',", "('deps', 'text',"),
        'object-plain': (B, "name if names.count(name) == 1 else '%d_%s' % (number, name)", 'name'),
        'defines-all': (B, 'if reached is None or scan.system_read', 'if True or scan.system_read'),
        'work-by-name': (B, "work = Path(values['out']) / 'obj' / output.relative_to(values['out'])",
                         "work = Path(values['out']) / 'obj' / name"),
        'no-jobs-flag': (B, "'-j%d' % values['jobs']", "'-j1'"),
        'no-stage': (B, "step['install'] = STAGE + '/' + place if staging else place", "step['install'] = place"),
        'no-move': (B, '        os.replace(stage, output)', '        pass'),
        'no-target-values': (B, "mine.update(config['targets'][artifact['target']], target=artifact['target'])",
                             "mine.update(target=artifact['target'])"),
        'no-made-source': (B, "    if not path.is_relative_to(Path(values['out']).resolve()):", '    if True:'),
        'no-unlinked': (B, "args += [arg('text', 'unlinked' if missing else 'steps')", "args += [arg('text', 'steps')"),
        'no-runtime': (B, "read_files += expanded(mine.get('runtime', []) + mine.get('guard', []), mine)",
                          'read_files += []'),
        'forced-prefix': (B, "flag.startswith(tuple(long + '=' for long in scan.FORCED_LONG))",
                             'flag.startswith(scan.FORCED_LONG)'),
        'clash-parts': (B, "(any(artifact.get('test') for _, artifact in same) or len(set(parts)) < len(parts))",
                           'True'),
        'no-self': (B, '                 if entry.resolve() != Path(file).resolve()]', '                 ]'),
        'spec-always': (B, "    if not spec.is_file() or spec.read_text(encoding='utf-8') != text:", '    if True:'),
        'spec-jobs': (B, "if name != 'jobs'", 'if True'),
        'spec-values': (B, "'values': stated, ", "'values': {}, "),
        'graph-always': (B, "    if not graph.is_file() or graph.read_text(encoding='utf-8') != text:", '    if True:'),
        'wait-all': (B, '    args += objects\n',
                     "    args += objects + [arg('made', 'a%d' % (index - 1))] * (index > 0)\n"),
        'stage-twice': (B, ' and stage not in [one for one, _ in moves]\n                and (not output',
                        ' and (not output'),
        'spec-unstamped': (B, "'unstamped': artifact.get('unstamped', False)", "'unstamped': False"),
        'spec-unset': (B, "'unset': shared.UNSET,", "'unset': {},"),
        'stage-text': (B, 'stage not in [one for one, _ in moves]', '(stage, output) not in moves'),
        'hides-always': (B, "    if any('{flags}' in command and '{inputs}' not in command for command in commands):",
                         '    if True:')}
KINDS = ('built-main', 'built-tests', 'again', 'staged-move', 'made-source', 'link-made', 'link-file', 'unlinked',
         'input-folder', 'self-input', 'hid-plain', 'test-skipped', 'parts-order', 'part-filter', 'part-needed',
         'target-other', 'shipped-same', 'runtime', 'forced-made', 'staged-same', 'staged-dotted',
         'spec-unstamped', 'same-name', 'define-used', 'define-unused')


def one_case(shared, build, root, work, entry):
    def case(draw, name):
        config, args = rule_front.project_of(draw, entry == 'tests')
        digests.seen(entry, config, args)
        folder = (work / name).resolve()
        if entry == 'again':
            for one in config['artifact']:
                one.pop('test', None)
                one.pop('folder', None) if one.get('folder') == 'sub/..' else None
            args = [arg for arg in args if arg != '--pack']
            found = rule_front.again_faults(shared, build, config, args, root, folder)
            return found, rule_front.graph_kinds(config, args, 'main') - {'built-main', 'test-skipped'} | {'again'}
        found = rule_front.built_faults(shared, build, config, args, entry, root, folder)
        return found, rule_front.graph_kinds(config, args, entry) - {'self-input'}
    return case


def cases(shared, build, root, work):
    return {entry: one_case(shared, build, root, work, entry) for entry in ('main', 'tests', 'again')}


def checked(shared, build, seeds, work, mode):
    root = rule_front.setup(work)
    every, faults, reach, count = cases(shared, build, root, work), {}, {}, 0
    chosen = PARTS.get(mode, tuple(kind for kind in KINDS if FORCED[kind][0] in TABLES[TABLE]))
    entries = KEPT[TABLE] if mode == 'kept' else sorted({FORCED[kind][0] for kind in chosen})
    forced = {kind: FORCED[kind] for kind in chosen}
    lines = forced_lines(every, forced)
    stop = early(RULE, mode, lines, chosen, len(forced))
    if stop:
        return stop
    given = []
    digests.fresh()
    for seed in seeds:
        draw = drawn(seed)
        for entry in entries if mode == 'kept' else [entries[seed % len(entries)]]:
            count += 1
            found, kinds = tried(every[entry], draw, 'g%d' % count)
            faults.setdefault(seed, []).extend(found)
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
        given.append(digests.taken(work.resolve()))
    return report(RULE, seeds, faults, lines, reach, chosen, len(forced), given)


TABLE = 'graph'
TABLES = {'graph': ('main', 'tests'), 'again': ('again',)}
KEPT = {'graph': ('main', 'main', 'tests', 'main'), 'again': ('again',)}
PARTS = {'tests-built': ('test-skipped',), 'no-rank': ('parts-order',), 'no-needed': ('part-needed',),
         'no-part-filter': ('part-filter',), 'no-made-link': ('link-made',), 'inputs-not-folder': ('input-folder',),
         'sources-as-files': ('built-main',), 'no-deps': ('built-main',), 'work-by-name': ('made-source',),
         'no-jobs-flag': ('built-main',), 'no-stage': ('staged-move',), 'no-move': ('staged-move',),
         'no-target-values': ('target-other',), 'no-made-source': ('made-source',), 'no-unlinked': ('unlinked',),
         'no-runtime': ('runtime',), 'forced-prefix': ('hid-plain',), 'clash-parts': ('shipped-same',),
         'no-self': ('self-input',), 'spec-always': ('again',), 'spec-jobs': ('again',), 'spec-values': ('again',),
         'graph-always': ('again',), 'wait-all': ('link-file',), 'hides-always': ('forced-made',),
         'stage-twice': ('staged-same',), 'stage-text': ('staged-dotted',),
         'spec-unstamped': ('spec-unstamped',), 'spec-unset': ('built-main',), 'object-plain': ('same-name',),
         'defines-all': ('define-unused', 'define-used')}
FORCED = {'built-main': ('main', 1000), 'built-tests': ('tests', 1000), 'again': ('again', 1000),
          'staged-move': ('main', 1002), 'made-source': ('main', 1001), 'link-made': ('main', 1003),
          'link-file': ('main', 1001), 'unlinked': ('tests', 1005), 'input-folder': ('main', 1003),
          'self-input': ('again', 1003), 'hid-plain': ('main', 1004), 'test-skipped': ('main', 1001),
          'parts-order': ('main', 1001), 'part-filter': ('main', 1020), 'part-needed': ('main', 1004),
          'target-other': ('main', 1005), 'shipped-same': ('main', 1001), 'runtime': ('main', 1002),
          'forced-made': ('main', 1025),
          'staged-same': ('main', 1043),
          'staged-dotted': ('main', 1043), 'spec-unstamped': ('main', 1003), 'same-name': ('main', 1004),
          'define-used': ('main', 1004), 'define-unused': ('main', 1004)}
