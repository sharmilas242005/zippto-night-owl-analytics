-- Contribution margin since launch (primary cost-sheet definition + refund reversal sensitivity).
-- Primary formula (cost_sheet.json):
--   net_revenue = gross_margin_on_goods * (GMV - discount) + delivery_fee
--   variable_contribution = net_revenue - rider_cost - packaging_cost
--   fully_loaded_contribution = variable_contribution - night_store_cost
-- Night store cost covers every night-enabled store on every observed night
-- from launch through the last order date (56 nights x 16 stores = 896 store-nights),
-- including store-nights with zero orders.
--
-- Refund treatment:
--   Primary CM does NOT deduct refunds (they are reported separately as net GMV and refund rate).
--   Supplementary sensitivity deducts 22% gross-margin reversal on refunded GMV:
--     cm_after_refund_reversal = fully_loaded_contribution - (0.22 * refund_amount)

CREATE OR REPLACE VIEW delivered AS
SELECT * FROM read_parquet('data/processed/orders_enriched.parquet');

CREATE OR REPLACE VIEW store_nights AS
SELECT * FROM read_csv_auto('data/outputs/store_night_costs.csv', header = true);

SELECT 'night' AS period,
       COUNT(*) AS orders,
       ROUND(SUM(variable_contribution), 2) AS variable_contribution,
       ROUND((SELECT SUM(store_night_cost) FROM store_nights), 2) AS night_store_cost,
       ROUND(
           (SUM(variable_contribution) - (SELECT SUM(store_night_cost) FROM store_nights)) / COUNT(*),
           2
       ) AS cm_per_order_primary,
       ROUND(SUM(refund_margin_reversal), 2) AS refund_margin_reversal_22pct,
       ROUND(
           (
               SUM(variable_contribution)
               - (SELECT SUM(store_night_cost) FROM store_nights)
               - SUM(refund_margin_reversal)
           ) / COUNT(*),
           2
       ) AS cm_per_order_after_22pct_refund_reversal
FROM delivered
WHERE since_launch AND is_night

UNION ALL

SELECT 'day' AS period,
       COUNT(*) AS orders,
       ROUND(SUM(variable_contribution), 2) AS variable_contribution,
       0 AS night_store_cost,
       ROUND(SUM(variable_contribution) / COUNT(*), 2) AS cm_per_order_primary,
       ROUND(SUM(refund_margin_reversal), 2) AS refund_margin_reversal_22pct,
       ROUND(
           (SUM(variable_contribution) - SUM(refund_margin_reversal)) / COUNT(*),
           2
       ) AS cm_per_order_after_22pct_refund_reversal
FROM delivered
WHERE since_launch AND NOT is_night;

SELECT city,
       COUNT(*) AS night_orders,
       ROUND(
           (
               SUM(variable_contribution)
               - (
                   SELECT SUM(store_night_cost)
                   FROM store_nights s
                   WHERE s.city = delivered.city
               )
           ) / COUNT(*),
           2
       ) AS fully_loaded_cm_per_night_order_primary,
       ROUND(
           (
               SUM(variable_contribution)
               - (
                   SELECT SUM(store_night_cost)
                   FROM store_nights s
                   WHERE s.city = delivered.city
               )
               - SUM(refund_margin_reversal)
           ) / COUNT(*),
           2
       ) AS fully_loaded_cm_per_night_order_after_22pct_refund_reversal
FROM delivered
WHERE since_launch AND is_night
GROUP BY city
ORDER BY fully_loaded_cm_per_night_order_primary ASC;
