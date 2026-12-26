-- Twelve business questions. Definitions match questions.md.
-- Night = 00:00-03:59 IST (hours 0, 1, 2, 3). Day = 04:00-23:59 IST (stores closed 04:00-05:59 IST).
-- Since launch = on or after 2026-09-28 00:00:00 IST.
-- Q6 and Q7 (contribution margin) are implemented in sql/03_unit_economics.sql.
-- Paths are relative to the project root.

CREATE OR REPLACE VIEW orders AS
SELECT * FROM read_parquet('data/processed/cleaned_orders.parquet');

CREATE OR REPLACE VIEW refunds AS
SELECT * FROM read_parquet('data/processed/cleaned_refunds.parquet');

CREATE OR REPLACE VIEW assignments AS
SELECT * FROM read_parquet('data/processed/cleaned_assignments.parquet');

CREATE OR REPLACE VIEW stores AS
SELECT * FROM read_csv_auto('data/raw/stores.csv', header = true);

CREATE OR REPLACE VIEW rider_cost AS
SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv', header = true);

CREATE OR REPLACE VIEW cost_params AS
SELECT * FROM read_json_auto('data/raw/cost_sheet.json');

CREATE OR REPLACE VIEW delivered AS
SELECT * FROM orders WHERE status = 'DELIVERED';

-- Q1. Delivered orders after cleaning, full extract.
SELECT 'Q1' AS question_id, COUNT(*) AS result
FROM delivered;

-- Q2. Net GMV by city since launch.
WITH gmv AS (
    SELECT city, SUM(gmv) AS gmv
    FROM delivered
    WHERE since_launch
    GROUP BY city
),
refunded AS (
    SELECT parent_city AS city, SUM(refund_amount) AS refunds
    FROM refunds
    WHERE since_launch
    GROUP BY parent_city
)
SELECT 'Q2' AS question_id, g.city, g.gmv - COALESCE(r.refunds, 0) AS net_gmv
FROM gmv g
LEFT JOIN refunded r USING (city)
ORDER BY net_gmv DESC;

-- Q3. Night share of delivered orders since launch.
SELECT 'Q3' AS question_id,
       100.0 * AVG(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_order_share_pct
FROM delivered
WHERE since_launch;

-- Q4. AOV on GMV.
SELECT 'Q4' AS question_id,
       CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       AVG(gmv) AS aov
FROM delivered
WHERE since_launch
GROUP BY 2
ORDER BY 2;

-- Q5. On-time share.
SELECT 'Q5' AS question_id,
       CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       100.0 * AVG(CASE WHEN on_time THEN 1 ELSE 0 END) AS on_time_pct
FROM delivered
WHERE since_launch
GROUP BY 2
ORDER BY 2;

-- Q8. Night repeat rate among customers with at least one night order.
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT 'Q8' AS question_id,
       100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS night_repeat_pct
FROM night_customers;

-- Q9. Refunded GMV as a percentage of GMV.
WITH gmv AS (
    SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, SUM(gmv) AS gmv
    FROM delivered
    WHERE since_launch
    GROUP BY 1
),
refunded AS (
    SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, SUM(refund_amount) AS refunds
    FROM refunds
    WHERE since_launch
    GROUP BY 1
)
SELECT 'Q9' AS question_id, g.period, 100.0 * r.refunds / g.gmv AS refund_rate_pct
FROM gmv g
JOIN refunded r USING (period)
ORDER BY g.period;

-- Q10 and Q11 are properties of the raw file.
SELECT 'Q10' AS question_id, COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM read_csv_auto('data/raw/orders.csv', header = true, sample_size = -1);

SELECT 'Q11' AS question_id, COUNT(*) AS utc_stamped_rows
FROM read_csv_auto('data/raw/orders.csv', header = true, sample_size = -1, types = {'created_at': 'VARCHAR'})
WHERE ends_with(created_at, 'Z');

-- Q12. Night orders per assigned user. Users with zero orders remain in the denominator.
WITH night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
),
by_arm AS (
    SELECT a.experiment_group,
           SUM(COALESCE(n.night_orders, 0)) * 1.0 / COUNT(*) AS night_orders_per_user,
           COUNT(*) AS assigned_users
    FROM assignments a
    LEFT JOIN night n USING (customer_id)
    GROUP BY a.experiment_group
)
SELECT 'Q12' AS question_id, *
FROM by_arm
ORDER BY experiment_group;
