-- Model 5: Sample analytics query exhibiting intentional SQL anti-patterns for linter demo
SELECT *
FROM bronze_leases
WHERE UPPER(status) = 'ACTIVE'
  AND tenant_name LIKE '%Logistics%';
