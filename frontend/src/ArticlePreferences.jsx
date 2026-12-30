import React from 'react';
import { Check, Plus } from 'lucide-react';
import './article-preferences.css';

export const defaultTypes = ['adoption', 'launch'];
export const articleTypes = {
  adoption: '기업 도입 및 활용 사례',
  launch: '신규 제품 및 서비스 출시',
  innovation: '기술 개발 및 혁신',
  market: '시장 및 산업 동향',
  research: '연구 및 논문',
  policy: '정책 및 규제',
};

export default function ArticlePreferences({ value = defaultTypes, onChange, disabled }) {
  function toggle(key) {
    onChange(value.includes(key) ? value.filter(type => type !== key) : [...value, key]);
  }
  return <div className="article-preferences" role="group" aria-label="수집 카테고리">
    <div className="article-pref-title">수집 카테고리 <small>복수 선택</small></div>
    <p>기사 한 건에 여러 카테고리가 붙을 수 있습니다. 선택한 카테고리와 하나 이상 일치하는 기사만 후보에 포함합니다. 모두 해제하면 전체가 대상입니다.</p>
    <div className="article-pref-options">
      {Object.entries(articleTypes).map(([key, label]) => {
        const active = value.includes(key);
        const Icon = active ? Check : Plus;
        return <button type="button" key={key} aria-pressed={active} disabled={disabled}
          onClick={() => toggle(key)}><Icon size={15} aria-hidden="true"/>{label}</button>;
      })}
    </div>
  </div>;
}
