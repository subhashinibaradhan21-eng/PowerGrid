#!/usr/bin/env python3
"""MapReduce (Hadoop-streaming style) - word-count style summary of readings.
Mapper: for every hourly reading emit  "<category>|H<hour>|<load_band>   1"
Load band: LOW < 0.5 kWh, NORMAL 0.5-2.0, HIGH >= 2.0 (per meter-hour)."""
import sys, csv
for i, row in enumerate(csv.reader(sys.stdin)):
    if i == 0 and row[0] == "meter_id": continue          # header
    cat, hour, kwh = row[2], int(row[4]), float(row[5])
    band = "LOW" if kwh < 0.5 else "NORMAL" if kwh < 2.0 else "HIGH"
    print(f"{cat}|H{hour:02d}|{band}\t1")
