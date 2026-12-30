import React from 'react';
import { Check, Plus } from 'lucide-react';
import './article-preferences.css';

export const defaultTypes = ['adoption', 'launch'];
export const articleTypes = {
  adoption: '기업 도입 및 활용 사례',
  launch: '제품 및 서비스 출시',
  innovation: '기술 개발 및 실증',
  market: '산업 동향 및 기업 전략',
  research: '연구 및 논문',
  policy: '정책 및 규제',
};

const criteria = {
  adoption: '실제 업무 적용, 본가동, 운영 성과',
  launch: '신규 AI 모델, 신제품, 서비스 출시와 주요 업데이트',
  innovation: '시제품 구현, 개념 검증(PoC), 현장 시험',
  market: '시장 분석, 투자·인수, 기업 협력, 사업 계획',
  research: '학술 논문, 알고리즘 제안, 연구용 벤치마크',
  policy: '정부 정책, 법령, 규제, 산업 표준',
};

export default function ArticlePreferences({ value = defaultTypes, onChange, disabled }) {
  function toggle(key) {
    onChange(value.includes(key) ? value.filter(type => type !== key) : [...value, key]);
  }
  return <div className="article-preferences" role="group" aria-label="수집 카테고리">
    <div className="article-pref-title">수집 카테고리 <small>복수 선택</small></div>
    <p>선택한 카테고리 중 하나 이상에 해당하는 기사만 추천합니다. 모두 해제하면 전체가 대상입니다.</p>
    <div className="article-pref-options">
      {Object.entries(articleTypes).map(([key, label]) => {
        const active = value.includes(key);
        const Icon = active ? Check : Plus;
        return <button type="button" key={key} aria-pressed={active} disabled={disabled}
          onClick={() => toggle(key)}><Icon size={15} aria-hidden="true"/>
          <span>{label}<small>{criteria[key]}</small></span>
        </button>;
      })}
    </div>
    <details className="article-pref-help">
      <summary>여러 카테고리에 해당하는 기사는 어떻게 분류하나요?</summary>
      <p>기사에서 확인된 사실마다 해당하는 카테고리를 붙입니다. 여러 개에 해당해도 점수는 달라지지 않습니다.</p>
      <ul>
        <li>신규 AI 모델을 논문에서 제안했다면 ‘연구 및 논문’, 모델 가중치나 API까지 공개했다면 ‘제품 및 서비스 출시’에도 포함합니다.</li>
        <li>신제품을 출시하고 고객사가 실제 업무에 도입했다면 ‘제품 및 서비스 출시’와 ‘기업 도입 및 활용 사례’에 포함합니다.</li>
        <li>로봇 현장 시험을 진행하면서 양산 계획을 발표했다면 ‘기술 개발 및 실증’과 ‘산업 동향 및 기업 전략’에 포함합니다.</li>
      </ul>
    </details>
  </div>;
}
