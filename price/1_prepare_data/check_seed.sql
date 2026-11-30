-- Kiểm tra 3.000 tin demo đã nạp đủ chưa (chỉ đọc). Chạy bằng psql -f, xem docs/HUONG_DAN_TRAIN.md.
SELECT split_part(status_reason, ' - vùng ', 2) AS zone, category, count(*) AS n,
       count(*) FILTER (WHERE status = 'PUBLISHED' AND active) AS published
FROM listings WHERE status_reason LIKE 'DEMO ML giá thuê%' GROUP BY 1, 2 ORDER BY 1, 2;

-- Kỳ vọng: 3000 tin, 3000 địa chỉ, 9000 ảnh; phí và chính sách có nhiều dòng mỗi tin.
SELECT count(*) AS demo_listings,
       (SELECT count(*) FROM listing_addresses a JOIN listings x ON x.id = a.listing_id WHERE x.status_reason LIKE 'DEMO ML giá thuê%') AS addresses,
       (SELECT count(*) FROM listing_media m JOIN listings x ON x.id = m.listing_id WHERE x.status_reason LIKE 'DEMO ML giá thuê%') AS media,
       (SELECT count(*) FROM listing_charges c JOIN listings x ON x.id = c.listing_id WHERE x.status_reason LIKE 'DEMO ML giá thuê%') AS charges,
       (SELECT count(*) FROM listing_policy_values p JOIN listings x ON x.id = p.listing_id WHERE x.status_reason LIKE 'DEMO ML giá thuê%') AS policies,
       (SELECT count(*) FROM listings) AS all_listings_in_db
FROM listings WHERE status_reason LIKE 'DEMO ML giá thuê%';

-- Điều kiện trước khi seed: tài khoản admin 'homespace' và catalog (đều phải có dòng).
SELECT u.username, r.name AS role, u.active FROM users u JOIN roles r ON r.id = u.role_id WHERE lower(u.username) = 'homespace';
SELECT (SELECT count(*) FROM amenities WHERE active) AS amenities,
       (SELECT count(*) FROM furnishing_items WHERE active) AS furnishing_items,
       (SELECT count(*) FROM listing_policy_definitions WHERE active) AS policy_definitions;
