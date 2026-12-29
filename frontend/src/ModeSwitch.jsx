import React from 'react';
import './service-mode.css';

export function userModeRequested() {
  return new URLSearchParams(location.search).get('workspace') === 'user';
}

export default function ModeSwitch({admin}) {
  function destination(mode) {
    const url = new URL(location.href);
    url.searchParams.set('workspace', mode);
    url.hash = '';
    return url.href;
  }
  return <div className="ax-service-mode" role="group" aria-label="화면 전환">
    <a href={destination('user')} aria-current={!admin ? 'true' : undefined}>사용자</a>
    <a href={destination('admin')} aria-current={admin ? 'true' : undefined}>관리자</a>
  </div>;
}
