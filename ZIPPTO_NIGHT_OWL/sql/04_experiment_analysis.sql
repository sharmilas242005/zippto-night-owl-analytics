-- Intention-to-treat experiment evaluation (assigned user is the experimental unit).
-- Zero-order assigned customers remain in every denominator.
-- NOTE: Fixed night store cost does not vary with assignment, so causal profit effect
-- is measured on variable contribution. Order-allocated CM is shown for descriptive reference only.

CREATE OR REPLACE VIEW delivered AS
SELECT * FROM read_parquet('data/processed/orders_enriched.parquet');

CREATE OR REPLACE VIEW assignments AS
SELECT * FROM read_parquet('data/processed/cleaned_assignments.parquet');

WITH night AS (
    SELECT customer_id,
           COUNT(*) AS night_orders,
           SUM(variable_contribution) AS night_var_cm,
           SUM(contribution_margin) AS night_alloc_cm
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT a.experiment_group,
       COUNT(*) AS assigned_users,
       SUM(COALESCE(n.night_orders, 0)) AS total_night_orders,
       ROUND(SUM(CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1 ELSE 0 END) * 1.0 / COUNT(*), 6) AS night_conversion,
       ROUND(SUM(COALESCE(n.night_orders, 0)) * 1.0 / COUNT(*), 6) AS night_orders_per_assigned_user,
       ROUND(SUM(COALESCE(n.night_var_cm, 0)) * 1.0 / COUNT(*), 4) AS night_variable_cm_per_assigned_user,
       ROUND(SUM(COALESCE(n.night_alloc_cm, 0)) * 1.0 / COUNT(*), 4) AS night_allocated_cm_descriptive_per_user
FROM assignments a
LEFT JOIN night n USING (customer_id)
GROUP BY a.experiment_group
ORDER BY a.experiment_group;
