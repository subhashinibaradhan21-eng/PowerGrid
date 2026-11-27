-- =====================================================================
-- 03_dml.sql  (MySQL 8.0)  DML for the monthly billing cycle
-- Run AFTER 01_schema.sql, 02_trigger.sql and 04_data.sql
-- =====================================================================
USE powergrid;

-- 1. Monthly billing run: generate next month's bills from usage.
--    The trigger fills energy/fixed/tax/amount/due_date automatically.
INSERT INTO bill (connection_id, bill_month, bill_date, units_consumed)
SELECT m.connection_id, mu.usage_month, DATE_ADD(mu.usage_month, INTERVAL 1 MONTH), mu.units_kwh
FROM monthly_usage mu
JOIN meter m ON m.meter_id = mu.meter_id
WHERE mu.usage_month = '2026-01-01'                       -- new cycle (Jan 2026)
  AND NOT EXISTS (SELECT 1 FROM bill b
                  WHERE b.connection_id = m.connection_id AND b.bill_month = mu.usage_month);

-- 2. Record a payment and mark the bill as paid
INSERT INTO payment (bill_id, paid_on, amount_paid, mode)
SELECT bill_id, '2026-02-05', amount, 'UPI' FROM bill
WHERE connection_id = 1 AND bill_month = '2026-01-01';

UPDATE bill b
SET b.status = 'PAID'
WHERE b.status <> 'PAID'
  AND (SELECT COALESCE(SUM(p.amount_paid),0) FROM payment p WHERE p.bill_id = b.bill_id) >= b.amount;

-- 3. Month-end: mark unpaid bills past their due date as OVERDUE
UPDATE bill SET status = 'OVERDUE'
WHERE status = 'PENDING' AND due_date < '2026-02-28';

-- 4. Customer-care update: change a consumer's contact number
UPDATE consumer SET phone = '9000000001' WHERE consumer_id = 1;
