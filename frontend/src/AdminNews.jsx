import React,{useEffect,useRef,useState} from 'react';
import {Search,ExternalLink,RefreshCw,Loader2,X,Newspaper} from 'lucide-react';
import AdminSelect from './AdminSelect';
import { articleTypes } from './ArticlePreferences';
import {authRequest} from './authApi';
import './admin-news-types.css';
const title=r=>r.newsletter_title||r.title;
const score=n=>n==null?'평가 대기':`${Number(n).toLocaleString('ko-KR',{maximumFractionDigits:1})}점`;
const displayScore=row=>row.total_score!=null&&!row.personalized?`기존 ${score(row.total_score)}`:score(row.total_score);
const day=s=>s?s.slice(0,10):'—';
function safeUrl(value){try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)?u.href:null;}catch{return null;}}
const typeNames={adoption:'Case',launch:'Launch',innovation:'Tech',market:'Market',research:'Research',policy:'Policy'};
function NewsTypes({row}){
 if(!row.article_types?.length)return <span aria-label="미분류">—</span>;
 return <div className="admin-news-types">{row.article_types.map(type=>
   <span key={type} data-type={type} title={articleTypes[type]}>{typeNames[type]||type}</span>
 )}</div>;
}
function Categories({row}){
 if(!row.article_types?.length)return null;
 return <span className="article-category-label">{row.article_types.map(t=>articleTypes[t]).join(' · ')}{row.category_match===false?' · 카테고리 불일치로 제외':''}</span>;
}
function ArticleDomain({url}){
 const href=safeUrl(url);
 const host=href?new URL(href).hostname:'—';
 return <span className="admin-news-domain" title={host}>{host}</span>;
}
function Reference({url}){const href=safeUrl(url);return href?<a className="admin-news-reference" href={href} target="_blank" rel="noopener noreferrer">원문 보기<ExternalLink size={14}/></a>:<span>—</span>;}
function Preview({id,subscription,onClose}){
 const ref=useRef(null);const [data,setData]=useState(null),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
 useEffect(()=>{const previous=document.activeElement;ref.current.showModal();return()=>previous?.focus();},[]);
 useEffect(()=>{const c=new AbortController();setData(null);setError('');authRequest(`/admin/news/${id}${subscription?`?subscription_id=${encodeURIComponent(subscription)}`:''}`,{signal:c.signal}).then(d=>{if(!c.signal.aborted)setData(d);}).catch(e=>{if(!c.signal.aborted)setError(e.message);});return()=>c.abort();},[id,subscription,attempt]);
 return <dialog ref={ref} className="admin-news-preview" aria-labelledby="admin-news-preview-title" onCancel={e=>{e.preventDefault();onClose();}}><header className="admin-panel-title"><h2 id="admin-news-preview-title">뉴스 미리보기</h2><button className="icon-button" aria-label="뉴스 미리보기 닫기" onClick={onClose}><X size={20}/></button></header>{error?<div className="auth-error" role="alert">{error}<button className="button" onClick={()=>setAttempt(v=>v+1)}>다시 불러오기</button></div>:data?<><h3>{title(data)}</h3><Categories row={data}/><div className="admin-news-meta"><span>{data.host}</span><time>{day(data.published_at)}</time><span className="admin-news-score">{displayScore(data)}</span><Reference url={data.url}/></div>{safeUrl(data.image_url)&&<a href={safeUrl(data.image_url)} target="_blank" rel="noopener noreferrer" title="원본 이미지 보기"><img key={data.image_url} className="admin-news-image" src={safeUrl(data.image_url)} alt={title(data)} referrerPolicy="no-referrer" onError={e=>{e.currentTarget.hidden=true;}}/></a>}<div className="admin-news-summary"><h4>{data.summary?'기사 요약':'수집된 기사 본문'}</h4><p>{data.summary||data.content||'저장된 기사 내용이 없습니다.'}</p></div></>:<div className="empty" role="status"><Loader2 className="spin"/>기사를 불러오는 중입니다.</div>}</dialog>;
}
export default function AdminNews(){
 const [page,setPage]=useState(1),[data,setData]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState(''),[revision,setRevision]=useState(0),[preview,setPreview]=useState(null);
 const [subscription,setSubscription]=useState('');
 const [options,setOptions]=useState([]);
 useEffect(()=>{
   const c=new AbortController();
   const params=new URLSearchParams({page:String(page)});
   if(subscription) params.set('subscription_id',subscription);
   setLoading(true);
   setData(null);
   setError('');
   authRequest(`/admin/news?${params}`,{signal:c.signal}).then(d=>{
     if(c.signal.aborted) return;
     setData(d);
     setOptions(d.subscriptions||[]);
   }).catch(e=>{
     if(!c.signal.aborted) setError(e.message);
   }).finally(()=>{
     if(!c.signal.aborted) setLoading(false);
   });
   return ()=>c.abort();
 },[page,subscription,revision]);
 const choices=[{value:'',label:'전체 구독'},...options.map(o=>({
   value:o.subscription_id,
   label:o.name+(o.status==='paused'?' (일시정지)':o.status==='cancelled'?' (해지)':''),
   description:o.owner_name
 }))];
 if(subscription&&!choices.some(o=>o.value===subscription)){
   choices.push({value:subscription,label:'선택한 구독'});
 }
 const filter=<div className="admin-news-filter">
   <AdminSelect label="구독" value={subscription} options={choices}
     onChange={id=>{setSubscription(id);setPage(1);}}/>
 </div>;
 return <main className="admin-page"><div className="page-heading"><div><div className="eyebrow">COLLECTED NEWS</div><h1>뉴스 관리</h1><p>{subscription?'선택한 구독의 맞춤 점수를 표시하며, 없으면 가장 최근 점수를 표시합니다.':'각 기사의 가장 최근 맞춤 점수입니다.'} 맞춤 평가 전의 점수는 ‘기존’으로 표시합니다.</p></div><button className="button" disabled={loading} onClick={()=>setRevision(v=>v+1)}><RefreshCw size={16}/>새로고침</button></div><section className="admin-panel admin-news-panel"><div className="admin-panel-title"><h2>수집된 뉴스 <span className="count">{data?.total?.toLocaleString('ko-KR')||0}</span></h2>{filter}<small>수집 최신순 · 페이지당 20개</small></div>{error?<p className="auth-error" role="alert">{error}</p>:loading?<div className="empty" role="status"><Loader2 className="spin"/>뉴스를 불러오는 중입니다.</div>:<div className="admin-table-scroll admin-news-table"><table><thead><tr><th scope="col">뉴스 제목</th><th scope="col">발행일</th><th scope="col">도메인</th><th scope="col">유형</th><th scope="col">맞춤 점수</th><th scope="col">미리보기</th></tr></thead><tbody>{data?.items.map(r=><tr key={r.article_id}><td><strong>{title(r)}</strong>{r.category_match===false&&<small>카테고리 불일치로 제외</small>}</td><td><time>{day(r.published_at)}</time></td><td><ArticleDomain url={r.url}/></td><td><NewsTypes row={r}/></td><td><span className={`admin-news-score ${r.total_score==null?'pending':''}`}>{displayScore(r)}</span></td><td><button className="icon-button" title="뉴스 미리보기" aria-label={`${title(r)} 미리보기`} onClick={()=>setPreview(r.article_id)}><Search size={18}/></button></td></tr>)}</tbody></table>{!data?.items.length&&<div className="empty"><Newspaper size={30}/>{!subscription?'수집된 뉴스가 없습니다.':'선택한 구독에서 수집된 뉴스가 없습니다.'}</div>}</div>}<div className="admin-pagination"><span>{data?.total?`${(page-1)*20+1}–${Math.min(page*20,data.total)} / ${data.total.toLocaleString('ko-KR')}건`:'0건'} · {page} 페이지</span><button className="button" disabled={loading||page===1} onClick={()=>setPage(p=>p-1)}>이전</button><button className="button" disabled={loading||!!error||!data?.has_next} onClick={()=>setPage(p=>p+1)}>다음</button></div></section>{preview&&<Preview id={preview} subscription={subscription} onClose={()=>setPreview(null)}/>}</main>;
}
