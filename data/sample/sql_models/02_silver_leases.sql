-- Model 2: Silver active leases view
CREATE VIEW silver_leases AS
SELECT
    l.lease_id AS lease_id,
    l.property_id AS property_id,
    l.tenant_id AS tenant_id,
    l.monthly_rent_usd AS monthly_rent_usd,
    l.leased_sqft AS leased_sqft
FROM bronze_leases l
WHERE l.status = 'ACTIVE';
