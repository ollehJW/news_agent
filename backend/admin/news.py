"""Paginated, administrator-only access to the global collected article store."""
from fastapi import APIRouter,Depends,HTTPException,Query
from backend.core.auth import admin_user,database

router=APIRouter(prefix='/api/admin/news',dependencies=[Depends(admin_user)])
PAGE_SIZE=20


@router.get('')
def list_news(page: int=Query(1,ge=1), subscription_id: str | None=None, include_initial: bool=True):
    # Scheduled collections are shared by subscriptions linked to the same sample.
    source = 'FROM articles a'
    collected = 'a.collected_at'
    args = ()
    if subscription_id is not None:
        # One row per sample/article even if it appeared in both collections.
        initial = '''UNION ALL SELECT sample_id, article_id, NULL AS collected_at
                     FROM sample_articles''' if include_initial else ''
        source = f'''FROM (
                SELECT sample_id, article_id, max(collected_at) AS collected_at
                FROM (SELECT sample_id, article_id, collected_at FROM subscripted_articles
                      {initial}) collected_articles
                WHERE sample_id=(SELECT sample_id FROM subscriptions WHERE subscription_id=?)
                GROUP BY sample_id, article_id
            ) sa
            JOIN articles a ON a.article_id=sa.article_id'''
        collected = 'COALESCE(sa.collected_at,a.collected_at)'
        args = (subscription_id,)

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
        items = [dict(r) for r in db.execute(f'''
            SELECT a.article_id,a.title,a.newsletter_title,a.published_at,a.total_score,a.url,
                   {collected} AS collected_at
            {source} ORDER BY {collected} DESC,a.article_id DESC LIMIT ? OFFSET ?''',
            (*args, PAGE_SIZE, (page-1)*PAGE_SIZE))]
    return dict(items=items, total=total, page=page, page_size=PAGE_SIZE,
                has_next=page*PAGE_SIZE<total, subscriptions=options)


@router.get('/{article_id}')
def preview_news(article_id: str):
    with database() as db:
        row=db.execute('''SELECT a.article_id,a.title,a.newsletter_title,a.published_at,a.total_score,a.url,
            a.summary,a.content,a.image_url,a.technical_score,a.organization_score,a.impact_score,d.host
            FROM articles a LEFT JOIN domains d USING(domain_id) WHERE a.article_id=?''',(article_id,)).fetchone()
        if not row:raise HTTPException(404,'기사를 찾을 수 없습니다.')
        return dict(row)
