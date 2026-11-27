-- =====================================================================
-- 05_queries.sql  Analytical queries (MySQL 8.0; also runs on SQLite 3.25+)
-- =====================================================================
USE powergrid;

-- Q1. Revenue by area and tariff (billed vs collected), 2025
SELECT v.area_name, v.category,
       ROUND(SUM(v.units_consumed),0)                        AS units_kwh,
       ROUND(SUM(v.amount),2)                                AS billed,
       ROUND(COALESCE(SUM(p.paid),0),2)                      AS collected,
       ROUND(100*COALESCE(SUM(p.paid),0)/SUM(v.amount),1)    AS collection_pct
FROM v_bill_detail v
LEFT JOIN (SELECT bill_id, SUM(amount_paid) AS paid FROM payment GROUP BY bill_id) p ON p.bill_id = v.bill_id
WHERE v.bill_year = 2025
GROUP BY v.area_name, v.category
ORDER BY billed DESC;

-- Q2. Defaulters: consumers with 2+ overdue bills and the amount outstanding
SELECT v.consumer_id, v.full_name, v.area_name,
       COUNT(*)                              AS overdue_bills,
       ROUND(SUM(v.amount),2)                AS outstanding,
       MIN(v.due_date)                       AS oldest_due_date
FROM v_bill_detail v
WHERE v.status = 'OVERDUE'
GROUP BY v.consumer_id, v.full_name, v.area_name
HAVING COUNT(*) >= 2
ORDER BY outstanding DESC
LIMIT 10;

-- Q3. Consumption slabs: connections grouped by average monthly units
WITH avg_use AS (
  SELECT connection_id, AVG(units_consumed) AS avg_units
  FROM v_bill_detail WHERE bill_year = 2025 GROUP BY connection_id)
SELECT CASE WHEN avg_units <= 100  THEN '1) 0-100 kWh'
            WHEN avg_units <= 200  THEN '2) 101-200 kWh'
            WHEN avg_units <= 400  THEN '3) 201-400 kWh'
            WHEN avg_units <= 1000 THEN '4) 401-1000 kWh'
            ELSE '5) Above 1000 kWh' END           AS consumption_slab,
       COUNT(*)                                     AS connections,
       ROUND(AVG(avg_units),1)                      AS avg_monthly_units
FROM avg_use
GROUP BY consumption_slab
ORDER BY consumption_slab;

-- Q4. Month-on-month change in units and revenue (window function LAG)
WITH m AS (
  SELECT bill_mon, SUM(units_consumed) AS units, SUM(amount) AS revenue
  FROM v_bill_detail WHERE bill_year = 2025 GROUP BY bill_mon)
SELECT bill_mon                                           AS month_no,
       ROUND(units,0)                                     AS units_kwh,
       ROUND(revenue,2)                                   AS revenue,
       ROUND(100*(revenue - LAG(revenue) OVER (ORDER BY bill_mon))
                 / LAG(revenue) OVER (ORDER BY bill_mon),1) AS revenue_mom_pct
FROM m ORDER BY bill_mon;

-- Q5. Average monthly units per connection by area and season (feeds the Python charts)
SELECT area_name, season, ROUND(AVG(units_consumed),1) AS avg_units
FROM v_bill_detail WHERE bill_year = 2025
GROUP BY area_name, season ORDER BY area_name, season;

-- Q6. Trigger demonstration (new bill -> amount calculated automatically)
-- INSERT INTO bill (connection_id, bill_month, bill_date, units_consumed, status)
-- VALUES (1, '2026-02-01', '2026-03-01', 250, 'PENDING');
-- SELECT bill_id, units_consumed, energy_charge, fixed_charge, tax_amount, amount, due_date
-- FROM bill WHERE connection_id = 1 AND bill_month = '2026-02-01';
