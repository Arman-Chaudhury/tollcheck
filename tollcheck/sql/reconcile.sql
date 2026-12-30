-- Preliminary and reconciled counts side by side. Only days loaded from both
-- files are compared; otherwise a day we never downloaded would look like
-- every crossing had vanished.
CREATE OR REPLACE VIEW comparison AS
WITH both_loaded AS (
    SELECT day FROM loads GROUP BY day HAVING count(DISTINCT dataset) = 2
),
first_count AS (
    SELECT crossing_date, crossing_hour, facility_id, direction, vehicle_class, sum(crossings) AS crossings
    FROM preliminary SEMI JOIN both_loaded ON crossing_date = day
    GROUP BY ALL
),
final_count AS (
    SELECT crossing_date, crossing_hour, facility_id, direction, vehicle_class, sum(crossings) AS crossings
    FROM reconciled SEMI JOIN both_loaded ON crossing_date = day
    GROUP BY ALL
)
-- FULL JOIN keeps rows that exist in only one file.
SELECT crossing_date, crossing_hour, facility_id, direction, vehicle_class,
       coalesce(f.crossings, 0)::BIGINT AS preliminary,
       coalesce(r.crossings, 0)::BIGINT AS reconciled
FROM first_count f
FULL JOIN final_count r USING (crossing_date, crossing_hour, facility_id, direction, vehicle_class);

-- Splits each bridge-hour's difference in two:
--   net       crossings added or removed overall
--   switched  crossings that left one direction and showed up in the other
-- If one direction loses 100 and the other gains 90, net is -10 and switched is
-- 90. A comparison of totals would only see the 10. `switched` is a minimum:
-- cars moving both ways within the same hour cancel out before we can see them.
CREATE OR REPLACE VIEW bridge_hours AS
WITH by_direction AS (
    SELECT crossing_date, crossing_hour, facility_id, direction,
           sum(preliminary) AS preliminary, sum(reconciled) AS reconciled,
           sum(reconciled) - sum(preliminary) AS difference
    FROM comparison GROUP BY ALL
)
SELECT crossing_date, crossing_hour, facility_id,
       sum(preliminary)::BIGINT AS preliminary,
       sum(reconciled)::BIGINT AS reconciled,
       sum(difference)::BIGINT AS net,
       least(sum(greatest(difference, 0)), sum(greatest(-difference, 0)))::BIGINT AS switched
FROM by_direction
GROUP BY ALL;
