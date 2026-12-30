import sqlite3
import unittest
from unittest.mock import patch

from backend.admin import news


class AdminNewsTest(unittest.TestCase):
    def test_subscription_collection_scope(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE subscriptions(subscription_id, sample_id, user_id, status);
            CREATE TABLE sample_details(sample_id, topic);
            CREATE TABLE users(user_id, full_name);
            CREATE TABLE subscription_settings(subscription_id, name);
            CREATE TABLE articles(article_id, title, newsletter_title, published_at, total_score, url, collected_at);
            CREATE TABLE sample_articles(sample_id, article_id);
            CREATE TABLE subscripted_articles(sample_id, article_id, collected_at);
            INSERT INTO users VALUES ('u','Owner');
            INSERT INTO subscriptions VALUES ('a','one','u','active'),('b','two','u','cancelled');
            INSERT INTO sample_details VALUES ('one','First'),('two','Second');
            INSERT INTO articles(article_id,collected_at) VALUES ('x',1),('y',2),('z',3);
            INSERT INTO sample_articles VALUES ('one','x'),('one','y');
            INSERT INTO subscripted_articles VALUES ('one','x',4),('two','z',5);
        """)
        with patch.object(news, 'database', return_value=db), patch.object(news, 'PAGE_SIZE', 1):
            self.assertEqual(news.list_news(1)['total'], 3)
            first = news.list_news(1, 'a')
            self.assertEqual(first['total'], 2)
            self.assertTrue(first['has_next'])
            self.assertEqual(first['items'][0]['article_id'], 'x')
            self.assertEqual(news.list_news(2, 'a')['items'][0]['article_id'], 'y')
            self.assertEqual(news.list_news(1, 'a', False)['total'], 1)
            self.assertEqual(news.list_news(1, 'b')['items'][0]['article_id'], 'z')
            self.assertEqual(news.list_news(1, 'unknown')['items'], [])
