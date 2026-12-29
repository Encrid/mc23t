# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import rule_front
from rule_base import drawn, early, report, tried

import digests

RULE = 'the refusals'
B = 'build'
S = 'shared'
CUTS = {'no-target-check': (B, "    if target not in config['targets']:", '    if False:'),
        'no-zig-check': (B, "zig = fetch.zig_found(config['zig']) or die(",
                            "zig = fetch.zig_found(config['zig']) or 'zig' or die("),
        'no-builtin': (S, '    if set(own) & set(values):', '    if False:'),
        'no-set-check': (S, '        if name not in own:', '        if False:'),
        'jobs-digit': (S, '    if not jobs.isdigit() or int(jobs) < 1:', '    if int(jobs) < 1:'),
        'jobs-zero': (S, '    if not jobs.isdigit() or int(jobs) < 1:', '    if not jobs.isdigit():'),
        'no-memory-check': (S, 'isinstance(each, int) and not isinstance(each, bool) and each > 0', 'True'),
        'no-tool-check': (B, 'found = shutil.which(located(path, values)) or die(',
                          'found = shutil.which(located(path, values)) or path or die('),
        'no-part-key': (B, "missing = [key for key in ('name', 'folder', 'uses', 'third_party') if key not in table]",
                        'missing = []'),
        'no-part-known': (B, "table = known(parts[part], 'part', '[parts.%s]' % part)", 'table = parts[part]'),
        'no-part-name': (B, '        if name not in parts:', '        if False:'),
        'no-part-stated': (B, "        if parts and 'part' not in table:", '        if False:'),
        'no-part-known-of': (B, "        if 'part' in table and table['part'] not in parts:", '        if False:'),
        'no-cycle': (B, "        die('the uses of the parts make a cycle: %s' % ' '.join(cycle.args[1]))",
                        '        return {}'),
        'no-tag-project': (B, '    if args.tag and not args.part and shared.config_of(args.root).get(',
                              '    if False and ('),
        'no-sources-check': (B, "        die('no file matches the sources of %s' % name)", '        pass'),
        'no-link-check': (B, "    if missing and 'unlinked' not in kind:", '    if False:'),
        'no-reads-check': (B, '        if maker is None or int(maker[1:]) >= index:', '        if False:'),
        'no-shadow': (B, '        if found:', '        if False:'),
        'no-twice': (B, '        if names.count(leaf) > 1:', '        if False:'),
        'case-twice': (B, 'names = [Path(file).name.casefold() for file in inputs]',
                       'names = [Path(file).name for file in inputs]'),
        'no-forced': (B, '    if read(artifact, mine) and flag:', '    if False:'),
        'forced-short': (B, 'flag.startswith(scan.FORCED) and not', 'flag in scan.FORCED and not'),
        'forced-long': (B, " or flag in scan.FORCED_LONG\n            or flag.startswith(tuple(long + '=' for long in "
                           "scan.FORCED_LONG))", ''),
        'no-kind-flags': (B, "expanded(kind.get('flags', []) + artifact.get('flags', []), mine)",
                          "expanded(artifact.get('flags', []), mine)"),
        'no-clash': (B, '        if len(same) > 1 and (any(', '        if False and (any('),
        'clash-tests': (B, "any(artifact.get('test') for _, artifact in same) or ", ''),
        'no-leave-check': (B, '        if leave not in kit:', '        if False:'),
        'no-license-check': (B, "        die('%s is not there, and the deliverable needs it' % missing[0])",
                                '        pass')}
PARTS = {'no-target-check': ('target',), 'no-zig-check': ('nozig',), 'no-builtin': ('builtin',),
         'no-set-check': ('set',), 'jobs-zero': ('jobs-zero',), 'jobs-digit': ('jobs',), 'no-memory-check': ('memory',),
         'no-tool-check': ('tool',), 'no-part-key': ('part-key',), 'no-part-known': ('part-extra',),
         'no-part-name': ('part-uses', 'part-arg'), 'no-part-stated': ('no-part', 'compose-part'),
         'no-part-known-of': ('bad-part',), 'no-cycle': ('cycle',), 'no-tag-project': ('tag-project',),
         'no-sources-check': ('sources',), 'no-link-check': ('link',), 'no-reads-check': ('reads',),
         'no-shadow': ('shadow',), 'no-twice': ('twice', 'twice-case'), 'case-twice': ('twice-case',),
         'no-forced': ('forced', 'forced-joined', 'forced-long', 'forced-kind'), 'forced-short': ('forced-joined',),
         'no-kind-flags': ('forced-kind',),
         'forced-long': ('forced-long',), 'no-clash': ('clash', 'clash-test'), 'clash-tests': ('clash-test',),
         'no-leave-check': ('leave',), 'no-license-check': ('license',)}
KINDS = rule_front.FAULTS


def cases(shared, build, root, work):
    return {fault: lambda draw, name, fault=fault: rule_front.refusal_case(shared, build, draw, root,
                                                                           (work / name).resolve(), fault)
            for fault in KINDS}


def checked(shared, build, seeds, work, mode):
    root = rule_front.setup(work)
    every, faults, reach, count = cases(shared, build, root, work), {}, {}, 0
    chosen = PARTS.get(mode, KINDS)
    lines = []
    for kind in chosen:
        seed, found = next((seed, result[0]) for seed, result in ((seed, tried(every[kind], drawn(seed),
                                                                               'f%d_%s' % (seed, kind)))
                                                                  for seed in range(1000, 1020)) if result[1])
        lines += ['seed %d of %s: %s' % (seed, kind, fault) for fault in found]
    stop = early(RULE, mode, lines, chosen, len(chosen))
    if stop:
        return stop
    given = []
    digests.fresh()
    for seed in seeds:
        draw = drawn(seed)
        for step in range(4 if mode == 'kept' else 2):
            count += 1
            found, kinds = tried(every[chosen[(seed * 4 + step) % len(chosen)]], draw, 'r%d' % count)
            faults.setdefault(seed, []).extend(found)
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
        given.append(digests.taken(work.resolve()))
    return report(RULE, seeds, faults, lines, reach, chosen, len(chosen), given)
