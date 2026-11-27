// CRUD on hourly smart-meter readings
use("powergrid");

// CREATE : one reading and a batch (e.g. a gateway pushing the latest hours)
db.meter_readings.insertOne({
  meter_id: 1, serial_no: "PGM-000001", consumer_id: 1, area: "Indiranagar", category: "Domestic",
  ts: ISODate("2025-07-01T00:00:00Z"), hour: 0, kwh: 0.41, voltage: 229.8, power_factor: 0.95 });
db.meter_readings.insertMany([
  { meter_id: 1, serial_no: "PGM-000001", consumer_id: 1, area: "Indiranagar", category: "Domestic",
    ts: ISODate("2025-07-01T01:00:00Z"), hour: 1, kwh: 0.37, voltage: 230.4, power_factor: 0.94 },
  { meter_id: 1, serial_no: "PGM-000001", consumer_id: 1, area: "Indiranagar", category: "Domestic",
    ts: ISODate("2025-07-01T02:00:00Z"), hour: 2, kwh: 0.35, voltage: 231.0, power_factor: 0.94 } ]);

// READ : last 24 hours of one meter, and every reading above 3 kWh in an hour
db.meter_readings.find({ meter_id: 1, ts: { $gte: ISODate("2025-06-30T00:00:00Z") } }).sort({ ts: -1 }).limit(24);
db.meter_readings.find({ kwh: { $gt: 3 } }, { _id: 0, meter_id: 1, ts: 1, kwh: 1 }).sort({ kwh: -1 }).limit(10);
db.meter_readings.find({ meter_id: 1, ts: { $gte: ISODate("2025-06-10T00:00:00Z"), $lt: ISODate("2025-06-11T00:00:00Z") } }).explain("executionStats"); // uses idx_meter_ts

// UPDATE : correct a faulty reading and tag it
db.meter_readings.updateOne({ meter_id: 1, ts: ISODate("2025-07-01T01:00:00Z") },
                            { $set: { kwh: 0.39, corrected: true } });
db.meter_readings.updateMany({ meter_id: 100, kwh: 0 }, { $set: { flag: "NO_SIGNAL" } });  // dead-meter hours

// DELETE : remove the test readings inserted above
db.meter_readings.deleteMany({ ts: { $gte: ISODate("2025-07-01T00:00:00Z") }, meter_id: 1 });
