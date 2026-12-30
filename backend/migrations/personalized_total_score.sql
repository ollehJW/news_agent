BEGIN;
SET LOCAL lock_timeout = '3s';
SELECT pg_advisory_xact_lock(741902630);

-- Preserve pre-ranking totals for historical editions and the shared evaluation cache.
ALTER TABLE wianews.articles
    ADD COLUMN IF NOT EXISTS base_score DOUBLE PRECISION CHECK (base_score BETWEEN 0 AND 100),
    ADD COLUMN IF NOT EXISTS ranked_at TEXT;
UPDATE wianews.articles SET base_score=total_score
WHERE ranked_at IS NULL AND base_score IS NULL AND total_score IS NOT NULL;

-- Stored generated columns also cover sample copies and prevent JSON/score drift.
ALTER TABLE wianews.sample_articles ADD COLUMN IF NOT EXISTS total_score INTEGER
    GENERATED ALWAYS AS ((ranking_json::jsonb->>'score')::integer) STORED CHECK (total_score BETWEEN 0 AND 100);
ALTER TABLE wianews.subscripted_articles ADD COLUMN IF NOT EXISTS total_score INTEGER
    GENERATED ALWAYS AS ((ranking_json::jsonb->>'score')::integer) STORED CHECK (total_score BETWEEN 0 AND 100);

WITH scores AS (
    SELECT article_id,sample_id,total_score,ranking_json FROM wianews.sample_articles
    UNION ALL
    SELECT article_id,sample_id,total_score,ranking_json FROM wianews.subscripted_articles
), latest AS (
    SELECT DISTINCT ON (s.article_id) s.article_id,s.total_score,
           coalesce(r.completed_at,r.started_at,a.scored_at,a.collected_at) AS ranked_at
    FROM scores s JOIN wianews.articles a USING(article_id)
    LEFT JOIN wianews.llm_requests r ON r.request_id=s.ranking_json::jsonb->>'request_id'
    WHERE s.total_score IS NOT NULL
    ORDER BY s.article_id,ranked_at DESC,s.sample_id,s.total_score DESC
)
UPDATE wianews.articles a SET total_score=l.total_score,ranked_at=l.ranked_at
FROM latest l WHERE a.article_id=l.article_id AND a.ranked_at IS NULL;
COMMIT;
