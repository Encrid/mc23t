# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""repeated_text finds each passage that 2 documents share.

1 fact in 2 places becomes 2 facts after the first change.

sentences_of  A passage stays inside of 1 sentence. Else 2 short sentences
              that follow each other would look like a copy.
quoted        A quote in a code span must keep its words, so 2 quotes of
              different texts are no copy.
CITATION      A citation points to a fact and does not state it.
"""
import collections
import re

from checks.documents import simplified_english
from core.arguments import arguments
from core.report import report
from core.settings import config_of

CITATION = re.compile(r'`[^`\n]*\.md`(?:,\s*\*[^*\n]+\*)?')
PUNCTUATION = re.compile(r'[^a-z0-9]')
JOIN = '\x01'


def unwrap(line):
    return simplified_english.SPAN.sub(lambda m: JOIN + re.sub(r'[\s|]+', JOIN, m.group()[1:-1]) + JOIN,
                                       CITATION.sub(' ', line))


def words(sentence):
    found = []
    for token in simplified_english.WORD.findall(sentence):
        parts = [part for part in (PUNCTUATION.sub('', piece.lower()) for piece in token.split(JOIN)) if part]
        found += [(part, ' '.join(parts) if JOIN in token else '') for part in parts]
    return found


def sentences_of(lines):
    text = list(lines)
    for start, end, _ in simplified_english.blocks(lines):
        text[start:end + 1] = [''] * (end + 1 - start)
    found = []
    for n, unit, _ in simplified_english.units([unwrap(line) for line in text]):
        for m in simplified_english.SENTENCE.finditer(unit):
            pairs = words(m.group())
            found.append((n, [word for word, _ in pairs], [span for _, span in pairs]))
    return found


def quoted(places):
    spans = [next(iter(found)) if len(found) == 1 else '' for found in places.values()]
    return all(spans) and len(set(spans)) == len(spans)


def shared_runs(units_by_file, size):
    grams = collections.defaultdict(dict)
    for name, found in sorted(units_by_file.items()):
        for line, said_words, held in found:
            for i in range(len(said_words) - size + 1):
                span = held[i] if len(set(held[i:i + size])) == 1 else ''
                grams[' '.join(said_words[i:i + size])].setdefault((name, line), set()).add(span)

    def shared(said_words, i):
        return len({name for name, _ in grams[' '.join(said_words[i:i + size])]}) > 1

    runs = {}
    for name, found in sorted(units_by_file.items()):
        for line, said_words, _ in found:
            i = 0
            while i <= len(said_words) - size:
                if not shared(said_words, i):
                    i += 1
                    continue
                end = i
                while end < len(said_words) - size and shared(said_words, end + 1):
                    end += 1
                places = {}
                for k in range(i, end + 1):
                    for place, spans in grams[' '.join(said_words[k:k + size])].items():
                        places.setdefault(place, set()).update(spans)
                run = ' '.join(said_words[i:end + size])
                runs[(run, tuple(sorted(places)))] = places
                i = end + 1
    kept = [(run, set(places)) for (run, _), places in runs.items() if not quoted(places)]
    return [(run, sorted(places)) for run, places in kept
            if not any(run != other and ' %s ' % run in ' %s ' % other and places <= more for other, more in kept)]


def main():
    root = arguments().root
    settings = config_of(root)
    documents = simplified_english.documents(root)
    found = shared_runs({path: sentences_of(lines) for path, lines in documents}, settings['repeated_text']['words'])
    report(['%s: %s' % (', '.join('%s:%d' % place for place in places), run)
            for run, places in sorted(found, key=lambda item: item[1])], len(documents), 'documents')
