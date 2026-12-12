-- Model 1: Silver cleaned properties view
CREATE VIEW silver_properties AS
SELECT
    p.property_id AS property_id,
    p.property_name AS property_name,
    p.market AS market,
    p.total_sqft AS total_sqft
FROM bronze_properties p
WHERE p.total_sqft > 0;
