"""Persist the last personalized total globally and keep each newsletter's own ranking."""
import json

from fastapi import HTTPException

from backend.core.auth import database, now
from backend.news.ranking import RANKING_VERSION, preferences, rank_newsletter, subscription_context


def save_latest_scores(db, ranked):
    # Called under the same transaction lock as the newsletter links.
    if ranked:
        stamp = now()
        db.executemany('UPDATE articles SET total_score=?,ranked_at=?,ranked_types=? WHERE article_id=?',
                       [(a['ranking']['score'], stamp, json.dumps(a['ranking']['article_types']), a['article_id']) for a in ranked])


async def subscription_ranking(sample_id, topic, types, articles, *, context):
    """Reuse collection scores at publication only when the ranking inputs still match."""
    pending = []
    for article in articles:
        ranking = json.loads(article['ranking_json']) if article.get('ranking_json') else {}
        if (article.get('subscription_score') is not None and ranking.get('topic') == topic
                and ranking.get('preferred_types') == types and ranking.get('version') == RANKING_VERSION
                and ranking.get('context') == context):
            article['total_score'] = article['subscription_score']
            article['ranking'] = ranking
        else:
            pending.append(article)

    if pending:
        ranked = await rank_newsletter(topic, pending, types, 'subscription_article_scoring', context=context)
        with database() as db:
            db.execute("SELECT pg_advisory_xact_lock(741902630)")
            sample = db.execute('SELECT topic FROM sample_details WHERE sample_id=?', (sample_id,)).fetchone()
            if (not sample or sample['topic'] != topic or preferences(db, sample_id) != types
                    or subscription_context(db, sample_id, topic) != context):
                raise HTTPException(409, '뉴스레터 설정이 변경되었습니다. 다시 평가해 주세요.')
            for a in ranked:
                a['ranking'].update(topic=topic, preferred_types=types, context=context)
                updated = db.execute('''UPDATE subscripted_articles SET ranking_json=?
                    WHERE sample_id=? AND article_id=?''',
                    (json.dumps(a['ranking'], ensure_ascii=False), sample_id, a['article_id']))
                if not updated.rowcount:
                    raise HTTPException(409, '구독 기사 목록이 변경되었습니다. 다시 평가해 주세요.')
            save_latest_scores(db, ranked)

    articles.sort(key=lambda a: a['url'])
    return sorted(articles, key=lambda a: (a['total_score'], a.get('published_at') or ''), reverse=True)
