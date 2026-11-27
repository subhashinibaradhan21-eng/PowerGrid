#!/bin/bash
# Local simulation of Hadoop streaming:  map | shuffle-sort | reduce
cd "$(dirname "$0")/.."
python3 mapreduce/mapper.py < data/readings.csv | sort | python3 mapreduce/reducer.py > mapreduce/output.txt
echo "keys: $(wc -l < mapreduce/output.txt)"; grep -E 'Domestic\|H(02|20)\|' mapreduce/output.txt
