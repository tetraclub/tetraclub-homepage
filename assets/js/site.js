'use strict';
const menu=document.querySelector('.menu'), nav=document.querySelector('.nav');
if(menu&&nav){menu.addEventListener('click',()=>{const open=menu.getAttribute('aria-expanded')!=='true';menu.setAttribute('aria-expanded',String(open));nav.classList.toggle('open',open)});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&nav.classList.contains('open')){menu.setAttribute('aria-expanded','false');nav.classList.remove('open');menu.focus()}});}
function openTarget(){let id;try{id=decodeURIComponent(location.hash.slice(1))}catch{return}const node=document.getElementById(id);if(node instanceof HTMLDetailsElement){node.open=true;requestAnimationFrame(()=>node.scrollIntoView({block:'start',behavior:'instant'}));}}
if(document.querySelector('.news-list')){openTarget();window.addEventListener('hashchange',openTarget);}
const form=document.querySelector('#contact-form');
if(form){const fields=['name','email','category','work','message'];const edit=document.querySelector('#edit-panel'),confirm=document.querySelector('#confirm-panel'),status=document.querySelector('#form-status'),send=document.querySelector('#send'),back=document.querySelector('#edit-back');let busy=false;
function showStatus(s){status.textContent=s;status.hidden=!s;}
function check(){let valid=true,first=null;for(const key of fields){const input=form.elements[key],err=document.querySelector('#error-'+key);let msg='';if(input.required&&!input.value.trim())msg='入力してください。';else if(input.validity.typeMismatch)msg='メールアドレスの形式をご確認ください。';else if(!input.validity.valid)msg='入力内容をご確認ください。';err.textContent=msg;input.setAttribute('aria-invalid',String(!!msg));if(msg){valid=false;first??=input;}}if(first)first.focus();return valid;}
for(const key of fields)form.elements[key].addEventListener('input',()=>{document.querySelector('#error-'+key).textContent='';form.elements[key].removeAttribute('aria-invalid')});
form.addEventListener('submit',e=>{e.preventDefault();showStatus('');if(!check())return;for(const key of fields){const input=form.elements[key];document.querySelector('#value-'+key).textContent=input.tagName==='SELECT'?(input.value?input.selectedOptions[0].textContent:'未選択'):(input.value||'未入力');}edit.hidden=true;confirm.hidden=false;document.querySelector('#confirm-heading').focus();});
back.addEventListener('click',()=>{confirm.hidden=true;edit.hidden=false;showStatus('');form.elements.name.focus()});
send.addEventListener('click',async()=>{if(busy)return;if(document.body.dataset.preview==='true'||location.protocol==='file:'){showStatus('試作版では送信できません。実際のメールは送信されていません。');return;}busy=true;send.disabled=true;back.disabled=true;send.textContent='送信中…';showStatus('');try{const data=new FormData(form);data.append('_subject','【てとら倶楽部】お問い合わせ／'+form.elements.category.value);const res=await fetch(form.dataset.endpoint,{method:'POST',body:data,headers:{Accept:'application/json'}});if(!res.ok)throw Error('send');location.replace('thanks.html');}catch(e){showStatus('送信できませんでした。入力内容は保持されています。時間をおいて再度お試しください。');busy=false;send.disabled=false;back.disabled=false;send.textContent='送信する';}});
}

// Sort by permanent production number, not by title or array position.
const catalogList=document.querySelector('#catalog-list'),catalogOrder=document.querySelector('#catalog-order');
const orderFromUrl=()=>new URLSearchParams(location.search).get('sort')==='asc'?'asc':'desc';
if(catalogList&&catalogOrder){
  const cards=Array.from(catalogList.querySelectorAll('.catalog-card'));
  function applyCatalogOrder(order){
    catalogOrder.value=order;
    const direction=order==='asc'?1:-1;
    cards.sort((a,b)=>direction*(Number(a.dataset.number)-Number(b.dataset.number)));
    for(const card of cards){
      catalogList.append(card);
      const link=card.querySelector('.detail-link');
      const url=new URL(link.getAttribute('href'),location.href);
      if(order==='asc')url.searchParams.set('sort','asc');else url.searchParams.delete('sort');
      link.href=url.href;
    }
  }
  function restoreCatalog(){
    applyCatalogOrder(orderFromUrl());
    if(location.hash){const target=document.getElementById(location.hash.slice(1));if(target&&catalogList.contains(target))requestAnimationFrame(()=>target.scrollIntoView({block:'start',behavior:'instant'}));}
  }
  catalogOrder.closest('.catalog-sort').hidden=false;
  restoreCatalog();
  catalogOrder.addEventListener('change',()=>{
    const url=new URL(location.href);
    if(catalogOrder.value==='asc')url.searchParams.set('sort','asc');else url.searchParams.delete('sort');
    url.hash='';
    try{history.replaceState(history.state,'',url.href);}catch(e){location.replace(url.href);return;}
    applyCatalogOrder(catalogOrder.value);
  });
  window.addEventListener('pageshow',e=>{if(e.persisted)restoreCatalog();});
  window.addEventListener('popstate',restoreCatalog);
}
// Keep the selected list order when returning from a product.
if(orderFromUrl()==='asc'){
  for(const link of document.querySelectorAll('.product-hero ~ a.back, .breadcrumbs a')){
    const url=new URL(link.getAttribute('href'),location.href);
    if(url.pathname.endsWith('/products.html')){url.searchParams.set('sort','asc');link.href=url.href;}
  }
}
