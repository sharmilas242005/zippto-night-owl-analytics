-- Intention-to-treat night orders per assigned user.
-- The denominator is every assigned customer, including customers with no orders.

CREATE OR REPLACE VIEW delivered AS
SELECT * FROM read_parquet('data/processed/orders_enriched.parquet');

CREATE OR REPLACE VIEW assignments AS
SELECT * FROM read_parquet('data/processed/cleaned_assignments.parquet');

WITH night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT a.experiment_group,
       COUNT(*) AS assigned_users,
       SUM(CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS night_conversion,
       SUM(COALESCE(n.night_orders, 0)) * 1.0 / COUNT(*) AS night_orders_per_assigned_user
FROM assignments a
LEFT JOIN night n USING (customer_id)
GROUP BY a.experiment_group
ORDER BY a.experiment_group;
