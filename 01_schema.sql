-- =====================================================================
-- PowerGrid : Smart Meter Electricity Consumption Analytics
-- 01_schema.sql   (MySQL 8.0)   DDL with constraints, normalised to 3NF
-- =====================================================================
DROP DATABASE IF EXISTS powergrid;
CREATE DATABASE powergrid CHARACTER SET utf8mb4;
USE powergrid;

CREATE TABLE area (
  area_id     INT PRIMARY KEY AUTO_INCREMENT,
  area_name   VARCHAR(60) NOT NULL UNIQUE,
  zone_type   ENUM('Urban','Semi-urban','Industrial','Rural') NOT NULL
);

CREATE TABLE tariff (
  tariff_id    INT PRIMARY KEY AUTO_INCREMENT,
  category     ENUM('Domestic','Commercial','Industrial','Agricultural') NOT NULL UNIQUE,
  fixed_charge DECIMAL(10,2) NOT NULL CHECK (fixed_charge >= 0)
);

-- slab rates kept in their own table (a tariff has many slabs) -> 3NF
-- a slab covers units in the range (from_units, to_units]; to_units NULL = open ended
CREATE TABLE tariff_slab (
  slab_id       INT PRIMARY KEY AUTO_INCREMENT,
  tariff_id     INT NOT NULL,
  from_units    INT NOT NULL CHECK (from_units >= 0),
  to_units      INT NULL,
  rate_per_unit DECIMAL(6,2) NOT NULL CHECK (rate_per_unit > 0),
  CONSTRAINT fk_slab_tariff FOREIGN KEY (tariff_id) REFERENCES tariff(tariff_id),
  CONSTRAINT uq_slab UNIQUE (tariff_id, from_units),
  CONSTRAINT ck_slab_range CHECK (to_units IS NULL OR to_units > from_units)
);

CREATE TABLE consumer (
  consumer_id INT PRIMARY KEY AUTO_INCREMENT,
  full_name   VARCHAR(80)  NOT NULL,
  phone       CHAR(10)     NOT NULL UNIQUE,
  email       VARCHAR(100) UNIQUE,
  address     VARCHAR(150) NOT NULL,
  area_id     INT NOT NULL,
  CONSTRAINT fk_consumer_area FOREIGN KEY (area_id) REFERENCES area(area_id)
);

-- one consumer can hold several service connections (home, shop, farm pump)
CREATE TABLE service_connection (
  connection_id INT PRIMARY KEY AUTO_INCREMENT,
  consumer_id   INT NOT NULL,
  tariff_id     INT NOT NULL,
  connected_on  DATE NOT NULL,
  status        ENUM('ACTIVE','DISCONNECTED') NOT NULL DEFAULT 'ACTIVE',
  CONSTRAINT fk_conn_consumer FOREIGN KEY (consumer_id) REFERENCES consumer(consumer_id),
  CONSTRAINT fk_conn_tariff   FOREIGN KEY (tariff_id)   REFERENCES tariff(tariff_id)
);

CREATE TABLE meter (
  meter_id      INT PRIMARY KEY AUTO_INCREMENT,
  connection_id INT NOT NULL UNIQUE,                -- one smart meter per connection
  serial_no     VARCHAR(20) NOT NULL UNIQUE,
  meter_type    ENUM('1-phase','3-phase') NOT NULL,
  installed_on  DATE NOT NULL,
  CONSTRAINT fk_meter_conn FOREIGN KEY (connection_id) REFERENCES service_connection(connection_id)
);

-- monthly units per meter, rolled up from the hourly MongoDB readings
CREATE TABLE monthly_usage (
  meter_id    INT  NOT NULL,
  usage_month DATE NOT NULL,                        -- first day of the month
  units_kwh   DECIMAL(10,2) NOT NULL CHECK (units_kwh >= 0),
  PRIMARY KEY (meter_id, usage_month),
  CONSTRAINT fk_usage_meter FOREIGN KEY (meter_id) REFERENCES meter(meter_id)
);

CREATE TABLE bill (
  bill_id        INT PRIMARY KEY AUTO_INCREMENT,
  connection_id  INT  NOT NULL,
  bill_month     DATE NOT NULL,                     -- consumption month (1st day)
  bill_date      DATE NOT NULL,
  due_date       DATE NULL,                         -- filled by trigger
  units_consumed DECIMAL(10,2) NOT NULL CHECK (units_consumed >= 0),
  energy_charge  DECIMAL(12,2) NULL,                -- filled by trigger
  fixed_charge   DECIMAL(10,2) NULL,                -- filled by trigger
  tax_amount     DECIMAL(10,2) NULL,                -- filled by trigger
  amount         DECIMAL(12,2) NULL,                -- filled by trigger
  status         ENUM('PENDING','PAID','OVERDUE') NOT NULL DEFAULT 'PENDING',
  CONSTRAINT fk_bill_conn FOREIGN KEY (connection_id) REFERENCES service_connection(connection_id),
  CONSTRAINT uq_bill UNIQUE (connection_id, bill_month)
);

CREATE TABLE payment (
  payment_id  INT PRIMARY KEY AUTO_INCREMENT,
  bill_id     INT NOT NULL,
  paid_on     DATE NOT NULL,
  amount_paid DECIMAL(12,2) NOT NULL CHECK (amount_paid > 0),
  mode        ENUM('UPI','CARD','NETBANKING','CASH','CHEQUE') NOT NULL,
  CONSTRAINT fk_pay_bill FOREIGN KEY (bill_id) REFERENCES bill(bill_id)
);

CREATE INDEX idx_bill_month   ON bill(bill_month);
CREATE INDEX idx_bill_status  ON bill(status, due_date);
CREATE INDEX idx_pay_bill     ON payment(bill_id);

-- ---------------------------------------------------------------------
-- View: flat bill detail with season, used by analytics and Python
-- ---------------------------------------------------------------------
CREATE VIEW v_bill_detail AS
SELECT b.bill_id, b.connection_id, c.consumer_id, c.full_name, a.area_id, a.area_name,
       t.category, b.bill_month, YEAR(b.bill_month) AS bill_year, MONTH(b.bill_month) AS bill_mon,
       CASE WHEN MONTH(b.bill_month) IN (3,4,5,6) THEN 'Summer'
            WHEN MONTH(b.bill_month) IN (7,8,9)   THEN 'Monsoon'
            ELSE 'Winter' END AS season,
       b.units_consumed, b.amount, b.status, b.due_date
FROM bill b
JOIN service_connection sc ON sc.connection_id = b.connection_id
JOIN consumer c            ON c.consumer_id    = sc.consumer_id
JOIN area a                ON a.area_id        = c.area_id
JOIN tariff t              ON t.tariff_id      = sc.tariff_id;
