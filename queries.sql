-- name: q01_filter
SELECT subscriber_id,name,city,monthly_charges_inr FROM subscribers
WHERE city IN ('Delhi','Pune') AND monthly_charges_inr BETWEEN 600 AND 900 AND name LIKE 'A%'
ORDER BY monthly_charges_inr DESC,subscriber_id LIMIT 10 OFFSET 5;
-- name: q02_plan_summary
SELECT plan_id,count(*) subscribers,avg(monthly_charges_inr) avg_charges_inr,100.0*sum(churned)/count(*) churn_rate_pct
FROM plans INNER JOIN subscribers USING(plan_id) GROUP BY plan_id ORDER BY plan_id;
-- name: q03_plan_leftjoin
SELECT p.plan_id,p.plan_name,count(s.subscriber_id) subscribers FROM plans p LEFT JOIN subscribers s USING(plan_id)
GROUP BY p.plan_id,p.plan_name ORDER BY p.plan_id;
-- name: q04_idle_agents
SELECT a.agent_id,agent_name FROM agents a LEFT JOIN tickets t USING(agent_id)
WHERE t.ticket_id IS NULL ORDER BY a.agent_id;
-- name: q05_set_operations
WITH b AS (SELECT DISTINCT subscriber_id FROM tickets WHERE category='billing'),
r AS (SELECT DISTINCT subscriber_id FROM tickets WHERE category='router')
SELECT (SELECT count(*) FROM (SELECT * FROM b UNION ALL SELECT * FROM r)) n_union_all,
(SELECT count(*) FROM (SELECT * FROM b UNION SELECT * FROM r)) n_union,
(SELECT count(*) FROM (SELECT * FROM b INTERSECT SELECT * FROM r)) n_intersect,
(SELECT count(*) FROM (SELECT * FROM b EXCEPT SELECT * FROM r)) n_billing_only;
-- name: q06_slow_billing_subscribers
WITH closed AS (SELECT * FROM tickets WHERE category='billing' AND resolution_hours IS NOT NULL),
summary AS (SELECT subscriber_id,count(*) n_tickets,avg(resolution_hours) avg_hours FROM closed GROUP BY subscriber_id)
SELECT * FROM summary WHERE avg_hours>(SELECT avg(resolution_hours) FROM closed)
ORDER BY avg_hours DESC,subscriber_id LIMIT 5;
-- name: q07_top_per_city
SELECT * FROM (
 SELECT city,subscriber_id,monthly_charges_inr,
 row_number() OVER(PARTITION BY city ORDER BY monthly_charges_inr DESC,subscriber_id) row_num,
 rank() OVER w rnk,dense_rank() OVER w dense_rnk,
 avg(monthly_charges_inr) OVER(PARTITION BY city) city_avg_charges_inr
 FROM subscribers WINDOW w AS (PARTITION BY city ORDER BY monthly_charges_inr DESC)
) ranked WHERE row_num<=3 ORDER BY city,row_num;
-- name: q08_usage_trend
WITH trend AS (
 SELECT *,lag(data_gb) OVER w prev,avg(data_gb) OVER (w ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) moving
 FROM monthly_usage WINDOW w AS (PARTITION BY subscriber_id ORDER BY month))
SELECT subscriber_id,data_gb usage_oct_gb,prev usage_sep_gb,
 round(100.0*(data_gb-prev)/prev,2) usage_change_pct,round(moving,2) usage_3m_avg_gb
FROM trend WHERE month='2026-10' ORDER BY subscriber_id;
-- name: q09_features
WITH trend AS (
 SELECT *,lag(data_gb) OVER w prev,avg(data_gb) OVER (w ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) moving
 FROM monthly_usage WINDOW w AS (PARTITION BY subscriber_id ORDER BY month)),
totals AS (SELECT subscriber_id,count(*) tickets_90d,round(avg(resolution_hours),2) avg_resolution_hours FROM tickets GROUP BY subscriber_id),
urgent AS (SELECT subscriber_id,count(*) high_priority_tickets FROM tickets WHERE priority='High' GROUP BY subscriber_id)
SELECT subscriber_id,line,contract,tenure_months,monthly_charges_inr,support_calls_30d,autopay,
 tickets_90d,avg_resolution_hours,high_priority_tickets,round(100.0*(data_gb-prev)/prev,2) usage_change_pct,
 round(moving,2) usage_3m_avg_gb,cancellation_reason,retention_offer_declined,churned
FROM subscribers INNER JOIN plans USING(plan_id) INNER JOIN trend USING(subscriber_id)
LEFT JOIN totals USING(subscriber_id) LEFT JOIN urgent USING(subscriber_id)
WHERE month='2026-10' ORDER BY subscriber_id;
