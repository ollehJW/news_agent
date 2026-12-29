BEGIN;
SET LOCAL lock_timeout = '3s';
ALTER TABLE wianews.sample_newsletters ADD COLUMN IF NOT EXISTS preferred_types TEXT
    NOT NULL DEFAULT '["adoption","launch"]';
ALTER TABLE wianews.articles ADD COLUMN IF NOT EXISTS article_type TEXT,
    ADD COLUMN IF NOT EXISTS maturity_score INTEGER CHECK (maturity_score BETWEEN 0 AND 100);
ALTER TABLE wianews.sample_articles ADD COLUMN IF NOT EXISTS ranking_json TEXT;
ALTER TABLE wianews.subscripted_articles ADD COLUMN IF NOT EXISTS ranking_json TEXT;
COMMIT;
