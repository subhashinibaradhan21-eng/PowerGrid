"""Loads the hourly readings into MongoDB and runs the peak-hour pipeline through pymongo.
Requires: pip install pymongo   and a running mongod on localhost:27017."""
import json, datetime as dt, os
from pymongo import MongoClient, ASCENDING, DESCENDING
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
col = MongoClient("mongodb://localhost:27017")["powergrid"]["meter_readings"]
col.drop()
batch = []
for line in open(f"{ROOT}/data/readings.ndjson"):
    d = json.loads(line); d["ts"] = dt.datetime.strptime(d["ts"]["$date"], "%Y-%m-%dT%H:%M:%SZ"); batch.append(d)
col.insert_many(batch)
col.create_index([("ts", ASCENDING)]); col.create_index([("meter_id", ASCENDING), ("ts", DESCENDING)])
print(col.count_documents({}), "readings loaded")
for r in col.aggregate([{"$group": {"_id": "$hour", "total": {"$sum": "$kwh"}}}, {"$sort": {"total": -1}}, {"$limit": 5}]): print(r)
