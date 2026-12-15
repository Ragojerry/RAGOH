-- RAGOH sample queries (read-only). Run with: docker compose exec db psql -U ragoh -d ragoh

-- 1. People by role and status
SELECT role, status, count(*) FROM users GROUP BY 1, 2 ORDER BY 1, 2;

-- 2. Projects and their teams with supervisors and collectors
SELECT c.name AS project, t.name AS team, a.name AS area,
       string_agg(u.username || ' (' || m.role_in_team || ')', ', ' ORDER BY m.role_in_team, u.username) AS members
FROM teams t JOIN campaigns c ON c.id = t.campaign_id JOIN admin_areas a ON a.id = t.admin_area_id
LEFT JOIN team_members m ON m.team_id = t.id AND m.active_to IS NULL LEFT JOIN users u ON u.id = m.user_id
GROUP BY 1, 2, 3 ORDER BY 1, 2;

-- 3. Visit coverage per collector
SELECT u.username, count(*) AS assigned,
       count(*) FILTER (WHERE a.status = 'completed') AS completed,
       count(*) FILTER (WHERE a.status IN ('not_found','refused')) AS not_found_or_refused
FROM assignments a JOIN users u ON u.id = a.collector_id
JOIN visit_points v ON v.id = a.visit_point_id AND v.deleted_at IS NULL
GROUP BY 1 ORDER BY 1;

-- 4. Submissions per form and day (Africa/Lagos)
SELECT f.name, (s.ended_at AT TIME ZONE 'Africa/Lagos')::date AS day, count(*)
FROM submissions s JOIN form_versions fv ON fv.id = s.form_version_id JOIN forms f ON f.id = fv.form_id
GROUP BY 1, 2 ORDER BY 2 DESC, 1;

-- 5. One answer across submissions (JSONB)
SELECT data->>'has_net' AS has_net, count(*) FROM submissions GROUP BY 1;

-- 6. Open flags by rule and severity
SELECT rule_id, severity, count(*) FROM flags WHERE status IN ('new','acknowledged','under_review')
GROUP BY 1, 2 ORDER BY 3 DESC;

-- 7. A collector's day summary
SELECT local_date, distance_m, n_stops, n_stops_at_points, completed, n_submissions, risk_score
FROM collector_day_summaries s JOIN users u ON u.id = s.user_id
WHERE u.username = 'col1' ORDER BY local_date DESC LIMIT 14;

-- 8. GPS points per month partition and oldest/newest fix
SELECT tableoid::regclass AS partition, count(*), min(recorded_at), max(recorded_at)
FROM gps_points GROUP BY 1 ORDER BY 1;

-- 9. Who looked at whose route (privacy audit)
SELECT l.created_at, a.username AS who, l.action, l.entity_id, l.details
FROM audit_logs l LEFT JOIN users a ON a.id = l.actor_id
WHERE l.action IN ('track_view', 'export') ORDER BY l.created_at DESC LIMIT 50;

-- 10. Table sizes
SELECT relname, pg_size_pretty(pg_total_relation_size(relid)) FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC LIMIT 15;
