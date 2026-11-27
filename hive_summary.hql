-- Hive equivalent of the MapReduce summary (run on the same CSV placed in HDFS)
CREATE EXTERNAL TABLE IF NOT EXISTS meter_readings_raw (
  meter_id INT, area STRING, category STRING, ts STRING, hr INT, kwh DOUBLE, voltage DOUBLE, power_factor DOUBLE)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ',' STORED AS TEXTFILE
LOCATION '/user/powergrid/readings/' TBLPROPERTIES ('skip.header.line.count'='1');

-- word-count style summary: how many readings fall in each load band for each category and hour
SELECT category, hr, CASE WHEN kwh < 0.5 THEN 'LOW' WHEN kwh < 2.0 THEN 'NORMAL' ELSE 'HIGH' END AS band,
       COUNT(*) AS readings
FROM meter_readings_raw
GROUP BY category, hr, CASE WHEN kwh < 0.5 THEN 'LOW' WHEN kwh < 2.0 THEN 'NORMAL' ELSE 'HIGH' END
ORDER BY category, hr, band;

-- peak-hour demand
SELECT hr, ROUND(SUM(kwh),1) AS total_kwh FROM meter_readings_raw GROUP BY hr ORDER BY total_kwh DESC LIMIT 5;
