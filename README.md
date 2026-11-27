# PowerGrid: Smart Meter Electricity Consumption Analytics (Problem 15)
Run order (MySQL 8): sql/01_schema.sql, 02_trigger.sql, 04_data.sql, 03_dml.sql, 05_queries.sql
Python: python/build_data.py (regenerates data), python/analysis.py (DB-API + charts; swap sqlite3 for mysql.connector)
MongoDB: mongoimport --db powergrid --collection meter_readings --file data/readings.ndjson, then mongodb/01..03 in mongosh
MapReduce: mapreduce/run_local.sh (Hadoop-streaming style), Hive version in mapreduce/hive_summary.hql
Verification done: SQL logic ran on SQLite (trigger amounts match the Python bill formula for all 2,100 bills); MapReduce ran locally.
Not executed here (no MySQL/MongoDB server): the MySQL scripts and the mongosh scripts. Mongo results on slide 5 were computed with equivalent pandas logic: re-run and replace with your own screenshots.
