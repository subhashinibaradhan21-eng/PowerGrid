-- =====================================================================
-- 02_trigger.sql  (MySQL 8.0)  Trigger that calculates the bill amount
-- BEFORE INSERT on bill : slab-wise energy charge + fixed charge + 5% tax
-- =====================================================================
USE powergrid;
DELIMITER //
CREATE TRIGGER trg_bill_calc
BEFORE INSERT ON bill
FOR EACH ROW
BEGIN
  DECLARE v_tariff INT;
  DECLARE v_fixed  DECIMAL(10,2);
  DECLARE v_energy DECIMAL(12,2);

  SELECT tariff_id INTO v_tariff FROM service_connection WHERE connection_id = NEW.connection_id;
  SELECT fixed_charge INTO v_fixed FROM tariff WHERE tariff_id = v_tariff;

  -- units falling inside each slab x that slab's rate
  SELECT COALESCE(SUM(GREATEST(0, LEAST(NEW.units_consumed, COALESCE(to_units, 1000000000)) - from_units)
                      * rate_per_unit), 0)
    INTO v_energy
    FROM tariff_slab WHERE tariff_id = v_tariff;

  SET NEW.energy_charge = ROUND(v_energy, 2);
  SET NEW.fixed_charge  = v_fixed;
  SET NEW.tax_amount    = ROUND((v_energy + v_fixed) * 0.05, 2);
  SET NEW.amount        = ROUND((v_energy + v_fixed) * 1.05, 2);
  SET NEW.due_date      = DATE_ADD(NEW.bill_date, INTERVAL 15 DAY);
END//
DELIMITER ;
