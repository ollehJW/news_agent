import json
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.admin.subscriptions import SourceConditions
from backend.integrations.llm_client import InvalidLLMResponse
from backend.news import ranking
from backend.news.scoring_rules import evaluation_complete
from backend.samples.workflows import SourcesBody


def article(kind, maturity, tech=70, impact=65):
    return dict(article_type=kind, maturity_score=maturity, technical_score=tech, impact_score=impact,
                newsletter_title=kind, summary='summary', article_id=kind, published_at='2026-01-01',
                url=f'https://example.com/{kind}', score_version='v2')


class NewsletterRankingTests(unittest.IsolatedAsyncioTestCase):
    def test_preference_validation_and_opt_out(self):
        for model in (SourcesBody, SourceConditions):
            args = dict(domains=[], search_all_domains=True, queries=['topic'] if model is SourceConditions else [])
            self.assertIsNone(model(**args).preferred_types)
            self.assertEqual(model(**args, preferred_types=[]).preferred_types, [])
            self.assertEqual(model(**args, preferred_types=['launch','launch','market']).preferred_types, ['launch','market'])
            with self.assertRaises(ValidationError):
                model(**args, preferred_types=['vendor'])

    def test_cache_and_bounds(self):
        item = article('launch', 80)
        self.assertTrue(evaluation_complete(item))
        self.assertFalse(evaluation_complete(dict(item, maturity_score=None)))
        self.assertTrue(evaluation_complete(dict(item, maturity_score=None, score_version='v1')))
        for bad in [101, -1, True, None]:
            with self.assertRaises(InvalidLLMResponse):
                ranking.rank_article(item, dict(reason='reason', relevance=bad, practicality=70), [])

    async def test_topic_and_type_specific_order_precedes_publication_cutoff(self):
        case = article('adoption', 86, 38, 45)
        paper = article('research', 42, 75, 68)
        case['total_score'] = 42
        paper['total_score'] = 69

        async def rates(messages, *args, **kwargs):
            data = json.loads(messages[1]['content'])
            values = [(84, 78), (78, 61)] if data['topic']=='manufacturing' else [(40, 30), (99, 91)]
            return json.dumps({'ratings': [
                dict(article_id=a['article_id'], article_types=[a['article_id']], relevance=r, practicality=p, reason='근거')
                for a, (r,p) in reversed(list(zip(data['articles'], values)))]})

        with patch.object(ranking,'chat_completion',side_effect=rates):
            async def run(topic, types):
                return await ranking.rank_newsletter(topic, [case.copy(),paper.copy()], types, 'sample_issue_scoring')
            ranked = await run('manufacturing', ['adoption','launch'])
            self.assertEqual([(a['article_id'],a['total_score']) for a in ranked], [('adoption',74),('research',67)])
            self.assertEqual(ranked[1]['ranking']['scores'],[78,61,42,75,68])
            self.assertFalse(ranking.eligible(ranked[1]['ranking']))
            neutral = await run('manufacturing', [])
            self.assertEqual(neutral[1]['ranking']['scores'][0],78)
            self.assertTrue(ranking.eligible(neutral[1]['ranking']))
            self.assertEqual(neutral[1]['total_score'], ranked[1]['total_score'])
            research = await run('engineering research', ['research'])
            self.assertEqual(research[0]['article_id'],'research')
            self.assertEqual(case['total_score'],42)
