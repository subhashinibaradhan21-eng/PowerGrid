// Aggregation pipelines for peak-hour demand and abnormal usage
use("powergrid");

// 1. Peak-hour demand: total and average kWh for each hour of the day across all meters
db.meter_readings.aggregate([
  { $group: { _id: "$hour", total_kwh: { $sum: "$kwh" }, avg_kwh: { $avg: "$kwh" }, readings: { $sum: 1 } } },
  { $project: { _id: 0, hour: "$_id", total_kwh: { $round: ["$total_kwh", 1] }, avg_kwh: { $round: ["$avg_kwh", 3] } } },
  { $sort: { total_kwh: -1 } },
  { $limit: 5 }
]);

// 2. Peak hour by tariff category (when does each customer type load the grid?)
db.meter_readings.aggregate([
  { $group: { _id: { category: "$category", hour: "$hour" }, total_kwh: { $sum: "$kwh" } } },
  { $sort: { "_id.category": 1, total_kwh: -1 } },
  { $group: { _id: "$_id.category", peak_hour: { $first: "$_id.hour" }, peak_kwh: { $first: "$total_kwh" } } },
  { $sort: { _id: 1 } }
]);

// 3. Abnormal usage: meter-days that are > 1.8x or < 0.2x the meter's own average day
db.meter_readings.aggregate([
  { $group: { _id: { meter: "$meter_id", day: { $dateToString: { format: "%Y-%m-%d", date: "$ts" } } },
              day_kwh: { $sum: "$kwh" } } },
  { $group: { _id: "$_id.meter", avg_day: { $avg: "$day_kwh" },
              days: { $push: { day: "$_id.day", kwh: "$day_kwh" } } } },
  { $unwind: "$days" },
  { $addFields: { ratio: { $divide: ["$days.kwh", "$avg_day"] } } },
  { $match: { $or: [ { ratio: { $gt: 1.8 } }, { ratio: { $lt: 0.2 } } ] } },
  { $project: { _id: 0, meter_id: "$_id", day: "$days.day", day_kwh: { $round: ["$days.kwh", 1] },
                avg_day_kwh: { $round: ["$avg_day", 1] }, ratio: { $round: ["$ratio", 2] },
                reason: { $cond: [ { $gt: ["$ratio", 1] }, "SPIKE", "NO_CONSUMPTION" ] } } },
  { $sort: { ratio: -1 } }
]);

// 4. Night-time surge: days where the 00:00-04:59 load is > 1.5x the meter's own all-hours average
//    (normal homes, shops and farms sit well below 1.0; heavy night load suggests a bypass or a faulty appliance)
db.meter_readings.aggregate([
  { $group: { _id: { meter: "$meter_id", day: { $dateToString: { format: "%Y-%m-%d", date: "$ts" } } },
              night_avg: { $avg: { $cond: [ { $lte: ["$hour", 4] }, "$kwh", null ] } },
              all_avg:   { $avg: "$kwh" } } },
  { $addFields: { night_ratio: { $divide: ["$night_avg", "$all_avg"] } } },
  { $match: { night_ratio: { $gt: 1.5 } } },
  { $group: { _id: "$_id.meter", surge_days: { $sum: 1 }, worst_ratio: { $max: "$night_ratio" } } },
  { $project: { _id: 0, meter_id: "$_id", surge_days: 1, worst_ratio: { $round: ["$worst_ratio", 2] } } },
  { $sort: { surge_days: -1 } }
]);

// 5. Monthly roll-up per meter -> this is what gets loaded into SQL monthly_usage
db.meter_readings.aggregate([
  { $group: { _id: { meter: "$meter_id", month: { $dateTrunc: { date: "$ts", unit: "month" } } },
              units_kwh: { $sum: "$kwh" } } },
  { $project: { _id: 0, meter_id: "$_id.meter", usage_month: "$_id.month", units_kwh: { $round: ["$units_kwh", 2] } } }
]);
