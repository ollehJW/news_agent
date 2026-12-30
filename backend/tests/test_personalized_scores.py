"""Exercise actual admin queries and the subscription cache without mail or provider calls."""
from contextlib import nullcontext
import sqlite3
import unittest
from unittest.mock import patch

from backend.admin import news
from backend.news import ranking, score_storage


class PersonalizedScoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.create_function('pg_advisory_xact_lock', 1, lambda _: None)
        db.executescript("""
            CREATE TABLE articles(article_id, title, newsletter_title, published_at, total_score,
                url, collected_at, ranked_at, summary, content, image_url, technical_score,
                organization_score, impact_score, domain_id, article_type, ranked_types);
            INSERT INTO articles(article_id,total_score,url) VALUES('a',69,'https://example.org');
            CREATE TABLE sample_articles(sample_id,article_id,total_score,ranking_json);
            INSERT INTO sample_articles VALUES('s1','a',74,NULL),('s2','a',82,NULL);
            CREATE TABLE subscripted_articles(sample_id,article_id,collected_at,ranking_json,
                total_score INTEGER GENERATED ALWAYS AS (json_extract(ranking_json,'$.score')) STORED);
            INSERT INTO subscripted_articles(sample_id,article_id) VALUES('s1','a');
            CREATE TABLE domains(domain_id,host);
            CREATE TABLE users(user_id,full_name);
            CREATE TABLE subscription_settings(subscription_id,name);
            CREATE TABLE sample_details(sample_id,topic,user_id);
            CREATE TABLE sample_queries(sample_id,position,query);
            INSERT INTO sample_details VALUES('s1','topic','u'),('s2','other','u');
            CREATE TABLE sample_newsletters(sample_id,preferred_types);
            INSERT INTO sample_newsletters VALUES('s1','[]');
            CREATE TABLE subscriptions(subscription_id,sample_id,user_id,status,created_at);
            INSERT INTO subscriptions VALUES('one','s1','u','active','2026'),('two','s2','u','active','2026');
        """)
        for module in (news, score_storage):
            ctx = patch.object(module, 'database', lambda: nullcontext(db))
            ctx.start()
            self.addCleanup(ctx.stop)

    def check_views(self, subscription, score):
        result = news.list_news(page=1, subscription_id=subscription)
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['items'][0]['total_score'], score)
        self.assertEqual(news.preview_news('a', subscription)['total_score'], score)

    def test_global_labels_and_scoped_overrides(self):
        self.db.execute("UPDATE articles SET article_type='research'")
        self.assertEqual(news.list_news(page=1)['items'][0]['article_types'], ['research'])
        self.db.execute("UPDATE articles SET ranked_types=?", ('["launch","adoption"]',))
        self.db.execute("UPDATE sample_articles SET ranking_json=? WHERE sample_id='s2'",
                        ('{"article_type":"innovation"}',))
        self.assertEqual(news.list_news(page=1)['items'][0]['article_types'], ['launch', 'adoption'])
        self.assertEqual(news.preview_news('a', 'two')['article_types'], ['innovation'])
        self.assertEqual(news.list_news(1,'two')['items'][0]['article_types'], ['innovation'])

    async def test_scoped_scores_and_scheduled_reuse_below_cutoff(self):
        self.check_views(None, 69)
        self.check_views('one', 74)

        async def rate(topic, rows, types, operation, *, context):
            rows[0].update(total_score=0, ranking={'score': 0, 'version': ranking.RANKING_VERSION, 'article_types': ['research'], 'preferred': True})
            return rows

        with patch.object(score_storage, 'rank_newsletter', side_effect=rate) as model:
            for _ in range(2):
                row = dict(self.db.execute("""SELECT a.*,s.ranking_json,s.total_score AS subscription_score
                    FROM articles a JOIN subscripted_articles s USING(article_id)""").fetchone())
                ranked = await score_storage.subscription_ranking('s1', 'topic', [], [row], context=score_storage.subscription_context(self.db, 's1', 'topic'))
                self.assertEqual(ranked[0]['total_score'], 0)
            model.assert_awaited_once()
        self.check_views(None, 0)
        self.assertEqual(news.list_news(page=1)['items'][0]['article_types'], ['research'])
        self.check_views('one', 0)
        self.assertEqual(news.preview_news('a', 'one')['article_types'], ['research'])
        self.check_views('two', 82)
        self.assertTrue(news.preview_news('a')['personalized'])
