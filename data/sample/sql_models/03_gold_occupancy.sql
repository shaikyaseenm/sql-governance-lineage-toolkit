-- Model 3: Gold property occupancy mart using CTE
CREATE VIEW gold_property_occupancy AS
WITH lease_rollup AS (
    SELECT
        sl.property_id AS property_id,
        SUM(sl.monthly_rent_usd) AS total_monthly_rent,
        SUM(sl.leased_sqft) AS total_leased_sqft
    FROM silver_leases sl
    GROUP BY sl.property_id
)
SELECT
    sp.property_id AS property_id,
    sp.property_name AS property_name,
    sp.market AS market,
    lr.total_monthly_rent AS total_monthly_rent,
    lr.total_leased_sqft AS total_leased_sqft
FROM silver_properties sp
JOIN lease_rollup lr ON sp.property_id = lr.property_id;
