import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date

from backend.news import ranking
from backend.integrations.llm_client import InvalidLLMResponse
from backend.subscriptions import publication


class CategoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.article = dict(article_id='story', article_type='launch', maturity_score=80,
                            technical_score=70, impact_score=65, newsletter_title='headline',
                            summary='factory rollout', url='https://example.org', published_at='2026-12-30')
        self.fit = dict(article_id='story', relevance=90, practicality=80,
                        article_types=['launch', 'adoption'], reason='근거')

    def test_release_and_field_trial_criteria_reach_both_prompts(self):
        from backend.news.news_scoring import SCORE_PROMPT
        for prompt in (SCORE_PROMPT, ranking.PROFILE_PROMPT, ranking.FIT_PROMPT):
            self.assertIn(ranking.CATEGORY_RULES, prompt)
            self.assertIn('NEW AI MODEL', prompt)
            self.assertIn('downloadable open weights', prompt)
            for key in ranking.CATEGORIES:
                self.assertIn(key + ' (', prompt)
        self.assertFalse(ranking.eligible({'version': 3, 'preferred': False}))
        self.assertTrue(ranking.eligible({'version': 2, 'preferred': False}))

    def test_model_release_can_be_research_without_matching_a_proposal(self):
        released = dict(self.fit, article_types=['launch', 'research'])
        proposal = dict(self.fit, article_types=['research'])
        for chosen in (['launch'], ['research']):
            self.assertTrue(ranking.eligible(ranking.rank_article(self.article, released, chosen)))
        self.assertFalse(ranking.eligible(ranking.rank_article(self.article, proposal, ['launch', 'innovation'])))

    def test_multi_label_union_does_not_change_score(self):
        for types, expected in [([], True), (['adoption'], True), (['launch','policy'], True),
                                (['research','innovation'], False), (['market','policy'], False)]:
            result = ranking.rank_article(self.article, self.fit, types)
            self.assertEqual(result['article_types'], ['launch', 'adoption'])
            self.assertEqual(ranking.eligible(result), expected)
            self.assertEqual(result['score'], 82)
            self.assertEqual(result['scores'][0], 90)
        self.assertEqual(len(ranking.CATEGORIES), 6)
        self.assertEqual(sum(ranking.WEIGHTS), 100)
        self.assertGreater(ranking.WEIGHTS[0], max(ranking.WEIGHTS[1:]))
        for bad in ([], None, ['fake'], ['launch', 'launch'], 'launch'):
            with self.assertRaises(InvalidLLMResponse):
                ranking.rank_article(self.article, dict(self.fit, article_types=bad), [])

    async def test_ratings_receive_title_topic_and_query_text_only(self):
        context = ranking.newsletter_context('subject', [{'query':'factory', 'request_id':'internal'}], 'title')
        with patch.object(ranking, 'chat_completion', return_value=json.dumps({'ratings':[self.fit]})) as call:
            await ranking.rank_newsletter('subject', [self.article], ['policy'], 'issue_scoring', context=context)
        payload = json.loads(call.await_args.args[0][1]['content'])
        self.assertEqual(payload['newsletter_title'], 'title')
        self.assertEqual(payload['topic'], 'subject')
        self.assertEqual(payload['collection_queries'], ['factory'])
        self.assertNotIn('internal', str(payload))
        self.assertNotIn('policy', str(payload))

    async def test_scheduled_exclusion_precedes_limit_and_never_backfills(self):
        day = date(2026,12,30)
        def row(score, match):
            return {'total_score': score, 'ranking': {'version': ranking.RANKING_VERSION, 'preferred': match}}
        excluded = [row(100, False) for _ in range(8)]
        selected = row(60, True)
        for rows, expected in [(excluded, []), (excluded+[selected, row(59,True)], [selected])]:
            choose = AsyncMock(return_value=([], None))
            with patch.multiple(publication, database=MagicMock(), coverage=lambda *a:(day,day),
                                existing_edition=lambda *a:None, preferences=lambda *a:['adoption'],
                                subscription_context=lambda *a:{}, subscription_ranking=AsyncMock(return_value=rows),
                                select_issues=choose):
                self.assertIsNone(await publication.get_edition({'sample_id':'test','topic':'topic'},day))
                if expected:
                    choose.assert_awaited_once_with('topic', expected, context={})
                else:
                    choose.assert_not_awaited()
