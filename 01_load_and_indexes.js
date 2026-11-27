// mongosh scripts for PowerGrid.  Load data first:
//   mongoimport --db powergrid --collection meter_readings --file data/readings.ndjson
// Then:  mongosh powergrid mongodb/01_load_and_indexes.js
use("powergrid");

// ---- time-based and lookup indexes -----------------------------------------
db.meter_readings.createIndex({ ts: 1 },                      { name: "idx_ts" });          // time-range scans
db.meter_readings.createIndex({ meter_id: 1, ts: -1 },        { name: "idx_meter_ts" });    // latest readings of one meter
db.meter_readings.createIndex({ area: 1, ts: 1 },             { name: "idx_area_ts" });     // area demand over a period
db.meter_readings.createIndex({ hour: 1, kwh: -1 },           { name: "idx_hour_kwh" });    // peak-hour analysis
// Option for production volumes: a native time-series collection (auto-bucketed by meter)
// db.createCollection("meter_readings_ts", { timeseries: { timeField: "ts", metaField: "meta", granularity: "hours" } });
// Retention: expire raw hourly data after 2 years
// db.meter_readings.createIndex({ ts: 1 }, { expireAfterSeconds: 63072000 });

printjson(db.meter_readings.getIndexes().map(i => i.name));
