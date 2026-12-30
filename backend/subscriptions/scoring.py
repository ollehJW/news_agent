"""Evaluate unscored subscription articles using the shared article cache."""
from backend.subscriptions.usage import subscription_sample_context
import asyncio
from backend.core.auth import database
from backend.core.error_storage import record_error
from backend.core.tracking import llm_user_context,subscription_collection_context
from backend.news.article_repository import decode
from backend.news.scoring_rules import evaluation_complete
from backend.news.news_scoring import score_articles
from backend.news.ranking import preferences, subscription_context
from backend.news.score_storage import subscription_ranking


async def score_sample_articles(sample_id,day,user_id):
    # Include older failures, not only articles inserted by today's collection.
    with database() as db:
        topic = db.execute('SELECT topic FROM sample_details WHERE sample_id=?', (sample_id,)).fetchone()[0]
        types = preferences(db, sample_id)
        context = subscription_context(db, sample_id, topic)
        articles=[decode(row) for row in db.execute("""SELECT a.*,sa.ranking_json,
            sa.total_score AS subscription_score, r.collection_date FROM articles a
            JOIN subscripted_articles sa USING(article_id)
            LEFT JOIN subscription_collection_runs r ON r.run_id=sa.run_id
            WHERE sa.sample_id=? ORDER BY sa.collected_at,a.article_id""",(sample_id,))]
    pending=[article for article in articles if not evaluation_complete(article)]
    # Also finish interrupted evaluations without bulk re-ranking historical editions.
    current = [a for a in articles if a['collection_date'] == day.isoformat()
               or (a['subscription_score'] is None and a['total_score'] is None)]
    if not pending and not current:return {'evaluated_count':0,'reused_count':len(articles)}
    usage_token=subscription_sample_context.set(sample_id)
    user_token=llm_user_context.set(user_id)
    collection_token=subscription_collection_context.set(None)
    async def progress(*args):pass
    try:
        async with asyncio.timeout(360):
            if pending:
                evaluations = await score_articles(topic,pending,day,progress,operation='subscription_article_scoring')
                by_id = {a['article_id']: a for a in pending}
                for result in evaluations:
                    by_id[result['article_id']].update(result)
            await subscription_ranking(sample_id, topic, types, current, context=context)
        return {'evaluated_count':len(pending),'reused_count':len(articles)-len(pending)}
    except Exception as error:
        record_error(user_id,'subscription_article_scoring',error)
        raise
    finally:
        subscription_collection_context.reset(collection_token)
        llm_user_context.reset(user_token)
        subscription_sample_context.reset(usage_token)
