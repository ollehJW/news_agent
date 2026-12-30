import React from 'react';
import { Check, Plus, Eye, ExternalLink, Loader2, X } from 'lucide-react';

import { articleTypes } from './ArticlePreferences';
import { weights, MAX_NEWSLETTER_ARTICLES } from './lib';
const previousWeights = [['주제 적합성',30],['산업 활용성',25],['기술 성숙도',20],['기술 혁신성',15],['산업 파급력',10]];
const categories = n => (n.articleTypes ?? [n.articleType]).map(t=>articleTypes[t]).filter(Boolean).join(' · ');
const legacyWeights = [['기술적 중요성', 40], ['기술 주체 경쟁력', 30], ['파급력', 30]];

export default function NewsSelection({ candidates, selected, busy, progress=0, progressMessage='', collectionStats=null, disabled=false, onToggle }) {
  const atLimit = selected.length >= MAX_NEWSLETTER_ARTICLES;
  const selectedIds = new Set(selected.map(item => item.id));
  return <section className="panel result-panel">
    <div className="selection-heading">
      <h2>수집한 뉴스 <span className="count">{busy ? '—' : candidates.length}</span></h2>
      <span aria-live="polite">기사 <b>{selected.length} / {MAX_NEWSLETTER_ARTICLES}개</b> 선택</span>
      <p>{collectionStats?.category_excluded_count>0&&<>카테고리 불일치로 {collectionStats.category_excluded_count}건을 제외했습니다. </>}최대 {MAX_NEWSLETTER_ARTICLES}개까지 선택합니다. {atLimit?'다른 기사를 추가하려면 선택한 기사 하나를 해제하세요.':'원하는 기사를 선택하거나 해제하세요.'}</p>
    </div>
    {busy ? <div className="empty" role="status"><Loader2 size={32} className="spin"/><h3>{progressMessage||'Agent가 뉴스를 분석하고 있습니다'}</h3><ol className="collection-stage-list">{['뉴스 수집','주제 확인·중복 통합','중요도 평가'].map((label,i)=><li key={label} className={i===progress?'active':i<progress?'done':''}>{i<progress?<Check size={14}/>:<span>{i+1}</span>}{label}</li>)}</ol></div>
      : !candidates.length?<div className="empty"><h3>선정할 뉴스가 없습니다</h3><p>카테고리, 수집 기간 또는 쿼리·도메인을 조정해 다시 수집해 주세요.</p></div>: candidates.map(n => <article className={`news-row selectable-news ${selectedIds.has(n.id) ? 'is-selected' : ''}`} key={n.id}>
        <label className="news-select-control" title={selectedIds.has(n.id)?'최종 후보에서 제외':atLimit?'선택한 기사 하나를 먼저 해제하세요.':'최종 후보에 추가'}>
          <input className="news-checkbox" type="checkbox" disabled={disabled || (atLimit && !selectedIds.has(n.id))} aria-label={`${n.title} 선택`} checked={selectedIds.has(n.id)} onChange={() => onToggle(n.id)}/>
          <span className="news-select-indicator" aria-hidden="true"><Check className="selected-mark" size={17} strokeWidth={2.5}/><Plus className="unselected-mark" size={17}/></span>
        </label>
        <div className="news-copy">
          <h3>{n.title}</h3>
          {n.articleTypes?.length>0&&<div className="article-category-label">{categories(n)}</div>}
          <div className="news-source"><span className="news-host" title={n.host}>{n.host}</span><time dateTime={n.date}>{n.date}</time><a href={n.url} target="_blank" rel="noreferrer">기사 원문<ExternalLink size={12}/></a></div>
        </div>
        <div className="news-actions">
          <button className="score score-trigger summary-trigger" popoverTarget={`summary-${n.id}`} aria-label={`${n.title} 요약 보기`}><Eye size={24}/><span>요약 보기</span></button>
          <button className="score score-trigger" popoverTarget={`reason-${n.id}`} aria-label={`중요도 ${n.score}점 추천 이유 보기`}><b>{n.score}</b><span>중요도 점수</span></button>
        </div>
        <div className="score-popover summary-popover" id={`summary-${n.id}`} popover="auto" role="dialog" aria-labelledby={`summary-title-${n.id}`}>
          <header><h3 id={`summary-title-${n.id}`}>기사 요약</h3><button popoverTarget={`summary-${n.id}`} popoverTargetAction="hide" aria-label="기사 요약 닫기"><X size={18}/></button></header>
          <p className="reason-news-title">{n.title}</p>
          {n.imageUrl&&<React.Fragment key={n.imageUrl}>
            <button className="summary-image-button" popoverTarget={`image-${n.id}`} aria-label={`${n.title} 이미지 원본 크기로 보기`} title="클릭하여 원본 크기로 보기">
              <img className="summary-article-image" src={n.imageUrl} alt={n.imageAlt||n.title} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={event=>{event.currentTarget.parentElement.hidden=true;}}/>
            </button>
            <div className="article-image-viewer" id={`image-${n.id}`} popover="auto" role="dialog" aria-label="기사 이미지 원본 크기">
              <header><strong>원본 이미지</strong><button popoverTarget={`image-${n.id}`} popoverTargetAction="hide" aria-label="원본 이미지 닫기"><X size={20}/></button></header>
              <div className="article-image-scroll"><img src={n.imageUrl} alt={n.imageAlt||n.title} loading="lazy" referrerPolicy="no-referrer"/></div>
            </div>
          </React.Fragment>}
          <p className="summary-article-text">{n.summary}</p>
        </div>
        <div className="score-popover" id={`reason-${n.id}`} popover="auto" role="dialog" aria-labelledby={`reason-title-${n.id}`}>
          <header><h3 id={`reason-title-${n.id}`}>추천 이유 <span>{n.score}점</span></h3><button popoverTarget={`reason-${n.id}`} popoverTargetAction="hide" aria-label="추천 이유 닫기"><X size={18}/></button></header>
          {n.reason&&<div className="article-rationale"><strong>{categories(n)}</strong>{n.reason}</div>}
          <dl>{(n.scores.length===5?(n.rankingVersion>=3?weights:previousWeights):legacyWeights).map(([label, weight], i) => <div key={label}><dt>{label} <small>{weight}%</small></dt><dd>{n.scores[i]}점</dd></div>)}</dl>
        </div>
      </article>)}
  </section>;
}
