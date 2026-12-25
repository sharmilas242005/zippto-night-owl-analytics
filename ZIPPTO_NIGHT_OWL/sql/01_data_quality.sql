-- Data-quality checks against the raw extract and the cleaned parquet files.
-- Run from the project root so the relative paths resolve.

CREATE OR REPLACE VIEW raw_orders AS
SELECT * FROM read_csv_auto('data/raw/orders.csv', header = true, sample_size = -1, types = {'created_at': 'VARCHAR'});

CREATE OR REPLACE VIEW cleaned_orders AS
SELECT * FROM read_parquet('data/processed/cleaned_orders.parquet');

CREATE OR REPLACE VIEW cleaned_refunds AS
SELECT * FROM read_parquet('data/processed/cleaned_refunds.parquet');

SELECT 'raw_rows' AS check_name, COUNT(*) AS result FROM raw_orders
UNION ALL
SELECT 'distinct_order_ids', COUNT(DISTINCT order_id) FROM raw_orders
UNION ALL
SELECT 'duplicate_order_rows', COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders
UNION ALL
SELECT 'utc_stamped_rows', COUNT(*) FROM raw_orders WHERE ends_with(CAST(created_at AS VARCHAR), 'Z')
UNION ALL
SELECT 'test_rows', COUNT(*) FROM raw_orders WHERE lower(CAST(is_test AS VARCHAR)) IN ('true', '1', 'yes')
UNION ALL
SELECT 'refund_rows_raw', COUNT(*) FROM raw_orders WHERE status = 'REFUNDED'
UNION ALL
SELECT 'cleaned_order_rows', COUNT(*) FROM cleaned_orders
UNION ALL
SELECT 'cleaned_delivered_orders', COUNT(*) FROM cleaned_orders WHERE status = 'DELIVERED'
UNION ALL
SELECT 'cleaned_refund_rows', COUNT(*) FROM cleaned_refunds
UNION ALL
SELECT 'refunds_missing_parent', COUNT(*)
FROM cleaned_refunds r
LEFT JOIN cleaned_orders o ON r.parent_order_id = o.order_id AND o.status = 'DELIVERED'
WHERE o.order_id IS NULL;
