import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.integrations import llm_client


class ArticleModelTests(unittest.IsolatedAsyncioTestCase):
    @patch.dict(os.environ, {'OPENAI_MODEL': 'default-deployment'})
    @patch.object(llm_client, 'finish_attempt')
    @patch.object(llm_client, 'start_attempt')
    @patch.object(llm_client, 'create_llm_client')
    async def test_request_and_usage_record_use_same_model(self, client, start, finish):
        create = AsyncMock(return_value=SimpleNamespace(choices=[
            SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content='{}', refusal=None))
        ]))
        client.return_value.__aenter__.return_value.chat.completions.create = create
        for operation, expected in (
            ('sample_article_preprocessing', 'gpt-6.2-sol'),
            ('subscription_article_preprocessing', 'gpt-6.2-sol'),
            ('issue_scoring', 'gpt-6.2-sol'),
            ('sample_issue_scoring', 'gpt-6.2-sol'),
            ('subscription_article_scoring', 'gpt-6.2-sol'),
            ('subscription_issue_selection', 'gpt-6.2-sol'),
            ('domain_recommendation', 'default-deployment'),
            ('sample_newsletter_summary', 'default-deployment'),
            ('subscription_newsletter_summary', 'default-deployment'),
        ):
            with self.subTest(operation=operation):
                await llm_client.chat_completion([], {}, operation=operation)
                start.assert_called_with(operation, expected)
                self.assertEqual(create.await_args.kwargs['model'], expected)
