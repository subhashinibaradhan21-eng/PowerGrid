#!/usr/bin/env python3
"""Reducer: sums the counts for each key (input arrives sorted by key)."""
import sys
cur, n = None, 0
for line in sys.stdin:
    key, v = line.rstrip("\n").split("\t")
    if key != cur:
        if cur is not None: print(f"{cur}\t{n}")
        cur, n = key, 0
    n += int(v)
if cur is not None: print(f"{cur}\t{n}")
