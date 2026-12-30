BEGIN;
SET LOCAL lock_timeout = '4s';
SELECT pg_advisory_xact_lock(741902630);

-- The latest multi-label evaluation accompanies articles.total_score.
ALTER TABLE wianews.articles ADD COLUMN IF NOT EXISTS ranked_types TEXT;
WITH rankings AS (
    SELECT article_id,ranking_json FROM wianews.sample_articles
    UNION ALL
    SELECT article_id,ranking_json FROM wianews.subscripted_articles
), latest AS (
    SELECT DISTINCT ON (s.article_id) s.article_id,(s.ranking_json::jsonb->'article_types')::text AS types
    FROM rankings s LEFT JOIN wianews.llm_requests r ON r.request_id=s.ranking_json::jsonb->>'request_id'
    WHERE jsonb_typeof(s.ranking_json::jsonb->'article_types')='array'
    ORDER BY s.article_id,r.completed_at DESC NULLS LAST,r.request_id
)
UPDATE wianews.articles a SET ranked_types=l.types FROM latest l
WHERE a.article_id=l.article_id AND a.ranked_types IS NULL;

-- Retain the existing issue IDs, ranks and archived HTML after catalog cleanup.
-- Live issues still use the original foreign keys and require a valid article.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['sample_issues','subscripted_issues'] LOOP
        IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                       WHERE table_schema='wianews' AND table_name=t AND column_name='archived_article_id') THEN
            EXECUTE format('ALTER TABLE wianews.%I ADD COLUMN archived_article_id TEXT,
                            ALTER COLUMN article_id DROP NOT NULL,
                            ADD CHECK ((article_id IS NULL) <> (archived_article_id IS NULL))', t);
        END IF;
    END LOOP;
END $$;
COMMIT;
