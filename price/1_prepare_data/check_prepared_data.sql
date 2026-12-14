-- Check that the 3,000 DEMO listings were loaded completely (read only). Run with psql -f; see docs/HUONG_DAN_TRAIN.md.
-- Demo listings are marked by status_reason starting with 'DEMO ML' (older rows keep their original Vietnamese suffix,
-- so the zone is read as the last word).
SELECT substring(status_reason from '[^ ]+$') AS zone, category, count(*) AS n,
       count(*) FILTER (WHERE status = 'PUBLISHED' AND active) AS published
FROM listings WHERE status_reason LIKE 'DEMO ML%' GROUP BY 1, 2 ORDER BY 1, 2;

-- Expected: 3000 listings, 3000 addresses, 30000 images (10 per listing); charges and policies have several rows per listing.
SELECT count(*) AS demo_listings,
       (SELECT count(*) FROM listing_addresses a JOIN listings x ON x.id = a.listing_id WHERE x.status_reason LIKE 'DEMO ML%') AS addresses,
       (SELECT count(*) FROM listing_media m JOIN listings x ON x.id = m.listing_id WHERE x.status_reason LIKE 'DEMO ML%') AS media,
       (SELECT count(*) FROM listing_charges c JOIN listings x ON x.id = c.listing_id WHERE x.status_reason LIKE 'DEMO ML%') AS charges,
       (SELECT count(*) FROM listing_policy_values p JOIN listings x ON x.id = p.listing_id WHERE x.status_reason LIKE 'DEMO ML%') AS policies,
       (SELECT count(*) FROM listings) AS all_listings_in_db
FROM listings WHERE status_reason LIKE 'DEMO ML%';

-- Preconditions before loading the data: the admin account 'homespace' and the catalogs (both queries must return rows).
SELECT u.username, r.name AS role, u.active FROM users u JOIN roles r ON r.id = u.role_id WHERE lower(u.username) = 'homespace';
SELECT (SELECT count(*) FROM amenities WHERE active) AS amenities,
       (SELECT count(*) FROM furnishing_items WHERE active) AS furnishing_items,
       (SELECT count(*) FROM listing_policy_definitions WHERE active) AS policy_definitions;
