import json
import os
import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.admin.subscriptions import SourceConditions
from backend.integrations import exa_search
from backend.integrations.llm_client import InvalidLLMResponse
from backend.recommendations.domain_generation import completed_queries
from backend.recommendations.query_storage import QueryBatch
from backend.samples.workflows import SourcesBody


class CollectionQueriesTests(unittest.IsolatedAsyncioTestCase):
    def test_recommendation_and_source_limits(self):
        queries = [f'topic {i}' for i in range(10)]
        for model in (QueryBatch, SourceConditions, SourcesBody):
            def parse(values):
                if model is SourcesBody:
                    return model(domains=[], queries=[{'query': q} for q in values])
                if model is SourceConditions:
                    return model(search_all_domains=True, queries=values)
                return model(queries=values)

            with self.subTest(model=model.__name__):
                self.assertEqual(len(parse(queries).queries), 10)
                with self.assertRaises(ValidationError):
                    parse(queries + ['extra'])
        self.assertEqual([q.query for q in completed_queries(json.dumps({'queries': queries}))], queries)
        with self.assertRaises(InvalidLLMResponse):
            completed_queries(json.dumps({'queries': queries + ['extra']}))

    async def test_search_dispatches_all_ten_and_rejects_invalid_counts_before_search(self):
        queries = [{'query': f'topic {i}'} for i in range(10)]
        today = date.today()
        progress = AsyncMock()
        with (patch.dict(os.environ, EXA_API_KEY='test'),
              patch.object(exa_search.httpx, 'AsyncClient') as client,
              patch.object(exa_search, 'record_results')):
            post = client.return_value.__aenter__.return_value.post
            post.return_value = exa_search.httpx.Response(200, json={'results': []})
            await exa_search.search_articles(queries, [], today, today, progress, search_all_domains=True)
            self.assertCountEqual([call.kwargs['json']['query'] for call in post.await_args_list],
                                  [q['query'] for q in queries])
            for invalid in ([], queries + [{'query': 'extra'}]):
                with self.assertRaises(HTTPException) as error:
                    await exa_search.search_articles(invalid, [], today, today, progress, search_all_domains=True)
                self.assertEqual(error.exception.status_code, 400)
            self.assertEqual(post.await_count, 10)
