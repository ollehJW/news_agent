import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeDomain, collectDemo, rankNews, escapeHTML } from './lib.js';
test('domain normalization accepts public hosts and rejects unsafe inputs',()=>{
  assert.equal(normalizeDomain('https://www.Example.com/blog'),'example.com');
  for(const value of ['javascript:alert(1)','https://user:pass@example.com','localhost','https://example.com:8080','bad host.com','-bad.com']) assert.throws(()=>normalizeDomain(value));
});
test('collection honors selected hosts and ranking removes duplicates before selecting at most seven',()=>{
  const data=collectDemo('React',[{name:'React',host:'react.dev'}],{start:'2026-09-01',end:'2026-09-07'});
  for (const issue of ['extra-1','extra-2']) data.push({...data[0],id:issue,issue});
  const ranked=rankNews(data);
  assert.equal(ranked.length,7);
  assert.equal(new Set(ranked.map(n=>n.issue)).size,7);
  assert.ok(data.every(n=>n.host==='react.dev'&&n.date==='2026-09-07'));
  assert.ok(ranked.every((n,i)=>n.score>=70&&(i===0||ranked[i-1].score>=n.score)));
  assert.equal(rankNews([{...data[0],scores:[0,0,0,0]}]).length,0);
});
test('HTML escaping preserves text without executable markup',()=>{
  const html=escapeHTML('<script>alert(1)</script><img>');
  assert.ok(!html.includes('<script>'));assert.ok(html.includes('&lt;script&gt;'));assert.ok(html.includes('&lt;img&gt;'));
});
