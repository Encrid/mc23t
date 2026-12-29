# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ctypes
import os
import platform
import re
import subprocess
import threading

from core.folders import WAIT
from core.report import die


def free_memory():
    if os.name == 'nt':
        class Status(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in ('phys', 'free_phys', 'commit', 'free_commit', 'virtual',
                                                        'free_virtual', 'free_extended')]
        code = Status(length=ctypes.sizeof(Status))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(code)):
            return None
        return min(code.free_phys, code.free_commit)
    if platform.system() == 'Darwin':
        try:
            said = subprocess.run(['vm_stat'], capture_output=True, text=True, check=True).stdout
            size = int(re.search(r'page size of (\d+)', said).group(1))
        except (OSError, subprocess.CalledProcessError, AttributeError):
            return None
        return size * sum(int(n) for n in re.findall(r'Pages (?:free|inactive|speculative|purgeable):\s+(\d+)', said))
    try:
        with open('/proc/meminfo', encoding='ascii') as info:
            return next(int(line.split()[1]) * 1024 for line in info if line.startswith('MemAvailable:'))
    except (OSError, StopIteration, ValueError):
        return None


def floor_of(config):
    floor = config['test'].get('memory_floor', 2 << 30)
    if not (isinstance(floor, int) and not isinstance(floor, bool) and floor >= 0):
        die('[test] memory_floor is a count of bytes, 0 or more')
    return floor


class Room:
    def __init__(self, floor):
        self.floor, self.busy, self.gate = floor, 0, threading.Condition()

    def __enter__(self):
        with self.gate:
            while self.floor and self.busy and (free_memory() or self.floor) < self.floor:
                self.gate.wait(WAIT)
            self.busy += 1

    def __exit__(self, *_):
        with self.gate:
            self.busy -= 1
            self.gate.notify_all()
