-- Night Owl: cleaning and the 12 business questions (DuckDB)
-- 1. Unzip the organiser's dataset (zippto_night_owl_v1.1.zip) into a folder named raw/
-- 2. From the repo folder run:  duckdb < sql/night_owl.sql

CREATE TABLE orders AS SELECT * FROM read_csv('raw/orders.csv', all_varchar = true);
CREATE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv');
CREATE TABLE experiment_assignment AS SELECT * FROM read_csv('raw/experiment_assignment.csv');
CREATE TABLE cost_rider_by_hour AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv');

-- ---------- Cleaning ----------
CREATE TABLE typed AS
SELECT order_id, customer_id, store_id, rider_id, status, source_system,
  CASE lower(trim(city))
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
    THEN CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP) + INTERVAL 330 MINUTE
    ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, promo_code,
  CAST(promised_minutes AS DOUBLE) AS promised_minutes,
  CAST(delivered_minutes AS DOUBLE) AS delivered_minutes, CAST(is_test AS BOOLEAN) AS is_test
FROM orders;
CREATE TABLE clean AS SELECT * FROM typed WHERE NOT is_test
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- ---------- Shared views ----------
CREATE VIEW delivered AS
SELECT o.*, extract(hour FROM ts_ist) AS hr, ts_ist >= '2026-09-28' AS since_launch,
  CASE WHEN extract(hour FROM ts_ist) < 4 THEN 'Night' ELSE 'Day' END AS part,
  0.22 * (gmv - discount) + delivery_fee - r.rider_cost_per_order - 7 AS margin
FROM clean o JOIN cost_rider_by_hour r ON r.hour = extract(hour FROM ts_ist)
WHERE status = 'DELIVERED';
CREATE VIEW refunds AS
SELECT d.order_id, d.city, d.part, d.since_launch, -r.gmv AS refund
FROM clean r JOIN delivered d ON d.order_id = replace(r.order_id, '-R', '')
WHERE r.status = 'REFUNDED';

-- ---------- Data quality counts ----------
SELECT (SELECT count(*) FROM orders) AS raw_rows,
  (SELECT count(DISTINCT order_id) FROM orders) AS after_duplicates,
  (SELECT count(*) FROM clean) AS after_test_orders,
  (SELECT count(*) FROM (SELECT DISTINCT * FROM orders)) AS rows_without_exact_copies,
  (SELECT count(*) FROM typed WHERE is_test) AS raw_test_rows,
  (SELECT count(*) FROM orders WHERE city NOT IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')) AS city_spellings;
SELECT status, count(*) AS cleaned_rows FROM clean GROUP BY status;

-- ---------- The 12 questions ----------
-- Question 1: Delivered orders after cleaning
-- Answer: 316,981
SELECT count(*) FROM delivered;

-- Question 2: Net GMV by city since launch, ranked
-- Answer: Bengaluru 32,123,772; Mumbai 29,164,027; Gurugram 17,017,373; Hyderabad 16,815,853
SELECT d.city, d.gmv - r.refund AS net_gmv
FROM (SELECT city, sum(gmv) gmv FROM delivered WHERE since_launch GROUP BY city) d
JOIN (SELECT city, sum(refund) refund FROM refunds WHERE since_launch GROUP BY city) r USING (city)
ORDER BY net_gmv DESC;

-- Question 3: Night share of orders since launch, %
-- Answer: 16.89
SELECT 100.0 * avg((part = 'Night')::INT) FROM delivered WHERE since_launch;

-- Question 4: Average order value, night and day
-- Answer: Night 475.08; day 575.30
SELECT part, avg(gmv) FROM delivered WHERE since_launch GROUP BY part;

-- Question 5: On-time %, night and day
-- Answer: Night 80.31; day 66.58
SELECT part, 100.0 * avg((delivered_minutes <= promised_minutes)::INT)
FROM delivered WHERE since_launch GROUP BY part;

-- Question 6: Contribution margin per order, night and day
-- Answer: Night -21.52; day 97.17
SELECT part, (sum(margin) - CASE WHEN part = 'Night' THEN 2300.0 * 56 *
  (SELECT count(*) FROM stores WHERE night_enabled) ELSE 0 END) / count(*)
FROM delivered WHERE since_launch GROUP BY part;

-- Question 7: Night margin per order by city, most negative first
-- Answer: Hyderabad -52.14; Gurugram -50.65; Mumbai -9.41; Bengaluru -1.77
SELECT d.city, sum(margin) / count(*) - 2300.0 * 56 * any_value(s.n) / count(*) AS per_order
FROM delivered d JOIN (SELECT city, count(*) n FROM stores WHERE night_enabled GROUP BY city) s USING (city)
WHERE since_launch AND part = 'Night' GROUP BY d.city ORDER BY per_order;

-- Question 8: Night repeat rate, %
-- Answer: 85.72
SELECT 100.0 * avg((n >= 2)::INT) FROM (SELECT customer_id, count(*) n
FROM delivered WHERE since_launch AND part = 'Night' GROUP BY customer_id);

-- Question 9: Refund rate, % of GMV
-- Answer: Night 2.72; day 1.81
SELECT d.part, 100.0 * r.refund / d.gmv
FROM (SELECT part, sum(gmv) gmv FROM delivered WHERE since_launch GROUP BY part) d
JOIN (SELECT part, sum(refund) refund FROM refunds WHERE since_launch GROUP BY part) r USING (part);

-- Question 10: Duplicate order rows removed
-- Answer: 3,702
SELECT count(*) - count(DISTINCT order_id) FROM orders;

-- Question 11: Raw rows with UTC timestamps
-- Answer: 102,224
SELECT count(*) FROM orders WHERE created_at LIKE '%Z';

-- Question 12: Night orders per assigned user (lift = free_delivery / control - 1)
-- Answer: free_delivery 0.747; control 0.650; lift 14.9%
SELECT e.experiment_group, count(DISTINCT e.customer_id) AS assigned, count(d.order_id) AS night_orders,
  count(d.order_id) * 1.0 / count(DISTINCT e.customer_id) AS per_user
FROM experiment_assignment e LEFT JOIN delivered d
  ON d.customer_id = e.customer_id AND d.since_launch AND d.part = 'Night'
GROUP BY e.experiment_group;

-- ---------- Unit economics ----------
-- Build-up per order, before night store cost
SELECT part, avg(gmv) AS gmv, avg(discount) AS discount, 0.22 * avg(gmv - discount) AS goods_margin,
  avg(delivery_fee) AS delivery_fee, avg(margin) AS margin_before_store
FROM delivered WHERE since_launch GROUP BY part;
-- By hour band and city, before night store cost
SELECT CASE WHEN hr < 4 THEN '00-04' WHEN hr < 10 THEN '06-10' WHEN hr < 16 THEN '10-16'
    WHEN hr < 22 THEN '16-22' ELSE '22-24' END AS band, city, count(*) AS orders, avg(margin) AS margin_before_store
FROM delivered WHERE since_launch GROUP BY band, city ORDER BY band, city;
