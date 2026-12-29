-- Replace the position check atomically, preserving all existing queries.
BEGIN;
SET LOCAL lock_timeout = '3s';
ALTER TABLE wianews.sample_queries
    DROP CONSTRAINT sample_queries_position_check,
    ADD CONSTRAINT sample_queries_position_check CHECK (position BETWEEN 1 AND 10);
COMMIT;
