-- Model 4: Gold market rollup mart
CREATE VIEW gold_market_summary AS
SELECT
    gpo.market AS market,
    SUM(gpo.total_monthly_rent) AS market_monthly_rent,
    SUM(gpo.total_leased_sqft) AS market_leased_sqft
FROM gold_property_occupancy gpo
GROUP BY gpo.market;
