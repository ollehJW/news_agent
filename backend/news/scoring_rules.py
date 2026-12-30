"""Base scores are only used before ranking. A personalized total includes fit and practicality."""
SCORE_VERSION = 'v2'
BASE_SCORES = ('technical_score', 'maturity_score', 'impact_score')


def weighted_scores(article):
    # Old editions keep their original scores, including the old organization component.
    if article.get('score_version') == 'v1':
        return {'total_score': article['base_score'] if 'base_score' in article else article['total_score']}
    if any(article.get(k) is None for k in BASE_SCORES):
        return {'total_score': None}
    points = sum(article[k] * w for k, w in zip(BASE_SCORES, (15, 20, 10)))
    return {'total_score': int(points / 45 + 0.5)}


def evaluation_complete(article):
    version = article.get('score_version')
    if version == 'v1':
        fields = ('technical_score', 'impact_score')
    elif version == SCORE_VERSION and article.get('article_type'):
        fields = BASE_SCORES
    else:
        return False
    return (bool((article.get('summary') or '').strip())
            and bool((article.get('newsletter_title') or '').strip())
            and all(type(article.get(k)) in (int, float) and 0 <= article[k] <= 100 for k in fields))
