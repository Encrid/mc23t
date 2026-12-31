# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""class_orders gives the order in which Python looks for a member of a class.

The class comes first, then those above it. A class that 2 others share comes
after both, and the bases of a line keep their order. Python calls it C3.

after        What `super()` in a class goes through.
in_order     None if no such order is possible. Python then makes no class.
class_orders Each class with its orders. It has several if a name of a base can
             mean several classes, as in the 2 ways of an `if`. If they are
             too many, each 2 classes above make 1 order, in both ways. A
             reader then finds each one that can come after another.
"""
import itertools

MOST = 8


def after(order: tuple, owner):
    return order[order.index(owner) + 1:]


def in_order(rows):
    found, rows = [], [row for row in rows if row]
    while rows:
        first = next((row[0] for row in rows if not any(row[0] in other[1:] for other in rows)), None)
        if first is None:
            return None
        found.append(first)
        rows = [left for left in (tuple(one for one in row if one != first) for row in rows) if left]
    return tuple(found)


def orders_with(owner, bases, orders):
    ways = [[(base, order) for base in sorted(names) for order in orders[base]] for names in bases]
    count = 1
    for way in ways:
        count *= len(way)
    found = {}
    if count <= MOST:
        for way in itertools.product(*ways):
            one = in_order([*(order for _, order in way), tuple(dict.fromkeys(base for base, _ in way))])
            found.update({(owner, *one): None} if one is not None else {})
    every = dict.fromkeys(one for way in ways for _, order in way for one in order)
    return tuple(found) or tuple((owner, *two) for two in itertools.permutations(every, min(len(every), 2)))


def class_orders(owners, bases):
    orders, left = {}, list(owners)
    while left:
        ready = [one for one in left if all(base in orders for names in bases.get(one, ()) for base in names)]
        for one in ready or left[:1]:
            known = [[base for base in names if base in orders] for names in bases.get(one, ())]
            orders[one] = orders_with(one, [names for names in known if names], orders)
        left = [one for one in left if one not in orders]
    return orders
