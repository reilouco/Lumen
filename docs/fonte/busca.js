(()=>{
  'use strict';
  const $ = id=>document.getElementById(id);
  const items = Array.from(document.querySelectorAll('main .sheet'));
  const search = $('search'), reveal = $('reveal'), result = $('result'), topics = $('topics');
  const links = Array.from(topics.querySelectorAll('a'));
  const titles = Array.from(topics.querySelectorAll('h2'));
  const simplify = text=>text.toLocaleLowerCase('pt-BR').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\s+/g,' ');
  const index = items.map(n=>simplify(n.querySelector('.content').textContent));
  const stats = () => {
    const n = items.filter(s=>!s.hidden).length;
    result.textContent = search.value.trim() ? (n === 1 ? '1 página encontrada' : n + ' páginas encontradas') : '29 páginas  ·  Ctrl + K para buscar';
    $('vazio').hidden = n>0;
    for(const h of titles) h.hidden=!h.parentElement.querySelector('a:not([hidden])');
  };
  const filter = ()=>{
    const words = simplify(search.value.trim()).split(' ').filter(Boolean);
    items.forEach((s,i)=>{
      const hide=words.length && (i<2 || !words.every(w=>index[i].includes(w)));
      s.hidden=links[i].hidden=Boolean(hide);
    });
    stats();
  };
  function drawer(open){
    topics.classList.toggle('open',open);
    reveal.setAttribute('aria-expanded',String(open));
  }
  reveal.onclick=()=>drawer(!topics.classList.contains('open'));
  $('print').onclick=()=>window.print();
  search.addEventListener('input',()=>{
    filter();
    if(window.innerWidth<=850) drawer(false);
    window.scrollTo(0,0);
  });
  document.addEventListener('click',e=>{
    const a=e.target.closest('a[href^="#"]');
    if(!a)return;
    const dest=$(a.hash.slice(1));
    if(!dest)return;
    if(search.value){search.value='';filter();}
    drawer(false);
    requestAnimationFrame(()=>dest.scrollIntoView({block:'start'}));
  });
  document.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();search.focus();search.select();}
    if(e.key==='Escape'){
      const at=items.find(n=>!n.hidden&&n.getBoundingClientRect().bottom>145);
      search.value='';filter();drawer(false);search.blur();
      if(at)at.scrollIntoView({block:'start'});
    }
    if(e.key==='Enter'&&document.activeElement===search){
      const first=links.find(a=>!a.hidden);if(first){search.blur();first.click();}
    }
  });
  let active,pending;
  function locationChanged(){
    pending=false;
    const idx=items.findIndex(n=>!n.hidden && n.getBoundingClientRect().bottom>Math.min(innerHeight*.35,310));
    if(idx<0||idx===active)return;
    active=idx;
    links.forEach((a,i)=>{a.classList.toggle('on',i===idx);if(i===idx)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');});
    const box=links[idx].getBoundingClientRect(),nav=topics.getBoundingClientRect();
    if(innerWidth>850&&(box.bottom>nav.bottom||box.top<nav.top))topics.scrollTop+=box.top-nav.top-nav.height/2;
  }
  window.addEventListener('scroll',()=>{if(!pending)requestAnimationFrame(locationChanged);pending=true;},{passive:true});
  window.addEventListener('hashchange',()=>{if(search.value){search.value='';filter();}});
  document.querySelectorAll('.links a[href^="https"],.steps a[href^="https"]').forEach(a=>{a.rel='noopener noreferrer';a.target='_blank';});
  stats();locationChanged();
})();
