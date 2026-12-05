/* Runs the page's script in a vm, with a stand-in DOM, so tests can call its functions.

   The page is built in memory from src/ (build.mjs), so the tests check the sources even before
   the built file is written. The script wires its form up as it loads, so every element it asks
   for is a stub that accepts whatever is done to it. */
import vm from 'node:vm';
import {build} from '../build.mjs';

/* An element that accepts whatever the page does to it while it loads. */
function stubElement(){
  const store = {classList: {add(){}, remove(){}, toggle(){}, contains: () => false}, style: {}, dataset: {}};
  return new Proxy(store, {
    get(t, k){
      if(k in t) return t[k];
      if(k === 'querySelectorAll') return () => [];
      if(k === 'querySelector' || k === 'closest') return () => stubElement();
      if(typeof k === 'string' && /^(add|remove|set|append|insert|focus|blur|click|scroll|dispatch)/.test(k)) return () => {};
      return undefined;
    },
    set(t, k, v){ t[k] = v; return true; },
  });
}

export function scriptOf(html){
  return [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).join('\n');
}

/* A fresh page: { V(name) reads a top-level binding, run(src) evaluates in the page, ctx, elements }. */
export function loadPage(html = build()){
  const elements = new Map();
  const document = {
    getElementById: id => elements.get(id) || elements.set(id, stubElement()).get(id),
    addEventListener(){}, querySelector: () => null, querySelectorAll: () => [],
    createElement: () => stubElement(), body: stubElement(), activeElement: null,
  };
  const window = {addEventListener(){}, open: () => null};
  const ctx = vm.createContext({document, window, location: {hash: '', href: 'http://localhost/values.html'},
    history: {replaceState(){}}, navigator: {onLine: true, clipboard: {}}, console, URL, URLSearchParams,
    setTimeout, clearTimeout, performance, AbortController, TextEncoder, Blob,
    fetch: () => Promise.reject(new Error('offline'))});
  vm.runInContext(scriptOf(html), ctx);
  return {ctx, elements, V: name => vm.runInContext(name, ctx), run: src => vm.runInContext(src, ctx)};
}

/* Values made in the vm's realm, compared with deepEqual in this one. */
export const plain = x => JSON.parse(JSON.stringify(x));
