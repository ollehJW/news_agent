"""Paginated, administrator-only access to the global collected article store."""
import json
from backend.news.ranking import has_category_filter
from fastapi import APIRouter,Depends,HTTPException,Query
from backend.core.auth import admin_user,database

router=APIRouter(prefix='/api/admin/news',dependencies=[Depends(admin_user)])
PAGE_SIZE=20


def news_source(subscription_id):
    if subscription_id is None:
        return 'FROM articles a', 'a.collected_at', 'a.total_score', 'a.ranked_at IS NOT NULL', ()
    # A later scheduled evaluation supersedes the initial sample for this newsletter only.
    source = '''FROM (
        SELECT article_id, max(collected_at) AS collected_at,
               coalesce(max(scheduled_score), max(sample_score)) AS total_score,
               coalesce(max(scheduled_rating), max(sample_rating)) AS rating
        FROM (
            SELECT sample_id, article_id, collected_at, total_score AS scheduled_score, NULL AS sample_score,
                   ranking_json AS scheduled_rating, NULL AS sample_rating
            FROM subscripted_articles
            UNION ALL
            SELECT sample_id, article_id, NULL, NULL, total_score, NULL, ranking_json FROM sample_articles
        ) links
        WHERE sample_id=(SELECT sample_id FROM subscriptions WHERE subscription_id=?)
        GROUP BY article_id
    ) sa JOIN articles a USING(article_id)'''
    return (source, 'coalesce(sa.collected_at,a.collected_at)', 'coalesce(sa.total_score,a.total_score)',
            'sa.total_score IS NOT NULL OR a.ranked_at IS NOT NULL', (subscription_id,))


def show_categories(item):
    ranking = json.loads(item.pop('rating') or '{}')
    primary = item.pop('article_type')
    latest = item.pop('ranked_types')
    if ranking.get('article_types'):
        item['article_types'] = ranking['article_types']
    elif ranking.get('article_type'):
        item['article_types'] = [ranking['article_type']]
    elif latest:
        item['article_types'] = json.loads(latest)
    else:
        item['article_types'] = [primary] if primary else []
    if has_category_filter(ranking):
        item['category_match'] = ranking['preferred']
    return item


@router.get('')
def list_news(page: int=Query(1,ge=1), subscription_id: str | None=None):
    source, collected, score, personalized, args = news_source(subscription_id)
    with database() as db:
        options = [dict(r) for r in db.execute('''
            SELECT s.subscription_id, COALESCE(st.name,n.topic) AS name,
                   u.full_name AS owner_name, s.status
            FROM subscriptions s JOIN sample_details n USING(sample_id)
            JOIN users u ON u.user_id=s.user_id
            LEFT JOIN subscription_settings st USING(subscription_id)
            ORDER BY CASE s.status WHEN 'active' THEN 0 WHEN 'paused' THEN 1 ELSE 2 END,
                     name, owner_name, s.subscription_id''')]
        total = db.execute('SELECT count(*) ' + source, args).fetchone()[0]
        items = [show_categories(dict(r)) for r in db.execute(f'''
            SELECT a.article_id,a.title,a.newsletter_title,a.published_at,{score} AS total_score,{personalized} AS personalized,a.url,a.article_type,a.ranked_types,
                   {"sa.rating" if subscription_id is not None else "NULL"} AS rating,
                   {collected} AS collected_at
            {source} ORDER BY {collected} DESC,a.article_id DESC LIMIT ? OFFSET ?''',
            (*args, PAGE_SIZE, (page-1)*PAGE_SIZE))]
    return dict(items=items, total=total, page=page, page_size=PAGE_SIZE,
                has_next=page*PAGE_SIZE<total, subscriptions=options)


@router.get('/{article_id}')
def preview_news(article_id: str, subscription_id: str | None=None):
    source, _, score, personalized, args = news_source(subscription_id)
    with database() as db:
        row=db.execute(f'''SELECT a.article_id,a.title,a.newsletter_title,a.published_at,{score} AS total_score,{personalized} AS personalized,a.url,a.article_type,a.ranked_types,
                   {"sa.rating" if subscription_id is not None else "NULL"} AS rating,
            a.summary,a.content,a.image_url,a.technical_score,a.organization_score,a.impact_score,d.host
            {source} LEFT JOIN domains d USING(domain_id) WHERE a.article_id=?''',(*args, article_id)).fetchone()
        if not row:raise HTTPException(404,'기사를 찾을 수 없습니다.')
        return show_categories(dict(row))
