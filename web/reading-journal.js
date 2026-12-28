/* shreve.ca reading journal — data is supplied by the synchronized JSON manifest. */
(function () {
  'use strict';
  const palette = ['#788D79','#BD9C72','#A9705C','#7A9099','#B5AE94','#63717B'];
  const validColor = c => /^#[0-9a-f]{6}$/i.test(c || '');
  const validDate = d => /^\d{4}-\d{2}-\d{2}$/.test(d || '');
  const hash = s => Array.from(String(s)).reduce((h,c)=>(Math.imul(31,h)+c.charCodeAt(0))>>>0,0);
  const labelFor = (title,author) => title + (author ? ' by '+author : '');
  const pages = v => Number.isInteger(v) && v > 0 && v <= 20000 ? v : 0;
  function isbnKey(value) {
    const s = String(value || '').replace(/[^0-9Xx]/g,'').toUpperCase();
    if (/^\d{9}[0-9X]$/.test(s)) {
      const d = '978'+s.slice(0,9);
      return d+((10-Array.from(d).reduce((sum,c,i)=>sum+Number(c)*(i%2?3:1),0)%10)%10);
    }
    return /^\d{13}$/.test(s) ? s : '';
  }
  function originalCover(value) {
    if (!value) return '';
    try {
      const url = new URL(value);
      const match = url.hostname==='cdn.micro.blog' && url.pathname.match(/^\/photos\/[^/]+\/(.+)$/);
      return match ? decodeURIComponent(match[1]) : url.href;
    } catch (_) { return ''; }
  }
  function readingOrder(a,b) {
    if (a.finished_date && b.finished_date) return b.finished_date.localeCompare(a.finished_date) || a.title.localeCompare(b.title);
    return (a.order ?? 99999) - (b.order ?? 99999) || a.title.localeCompare(b.title);
  }
  function model(gallery, live, annual, manifest, currentYear) {
    const readings = new Map(), latest = new Map();
    const store = record => {
      const key=isbnKey(record.isbn);
      if (gallery.has(key) && Number.isInteger(Number(record.year)))
        readings.set(String(record.id),{...record,isbn:key,year:Number(record.year)});
    };
    for (const record of manifest?.reads || []) store(record);
    for (const book of live) {
      const isbn=isbnKey(book.isbn);
      if (!gallery.has(isbn)||!validDate(book.finished_date)) continue;
      latest.set(isbn,book);
      const year=Number(book.finished_date.slice(0,4));
      for (const [id,r] of readings) if (id.startsWith('annual:')&&r.isbn===isbn&&r.year===year) readings.delete(id);
      store({id:String(book.id||isbn+':'+book.finished_date),isbn,year,finished_date:book.finished_date});
    }
    const normalize=s=>String(s||'').trim().toLowerCase().replace(/\s+/g,' ');
    for (const group of annual) for (const [order,book] of group.books.entries()) {
      let matches=[...gallery.values()].filter(g=>g.cover && originalCover(g.cover)===originalCover(book.cover));
      if (matches.length!==1) matches=[...gallery.values()].filter(g=>normalize(g.title)===normalize(book.title));
      if (matches.length!==1) continue;
      const isbn=matches[0].isbn,year=Number(group.year);
      if (![...readings.values()].some(r=>r.isbn===isbn&&r.year===year))
        store({id:'annual:'+year+':'+isbn,isbn,year,order});
    }
    function makeBook(entry,record) {
      const m=manifest?.editions?.[entry.isbn]||{}, recent=latest.get(entry.isbn)||{};
      const sameCover=originalCover(entry.cover)===originalCover(m.cover);
      const trusted=pages(m.page_count);
      const count=trusted || (pages(recent.page_count)>=16 ? recent.page_count : 0);
      const color=validColor(recent.background_color)?recent.background_color:
        sameCover&&validColor(m.color)?m.color:palette[hash(entry.isbn)%palette.length];
      return {...entry,...record,color,page_count:count,page_status:trusted?m.page_status:count?'reported':'unresolved'};
    }
    const dated=[...readings.values()].map(r=>makeBook(gallery.get(r.isbn),r));
    const known=new Set(dated.map(b=>b.isbn));
    const undated=[...gallery.values()].filter(b=>!known.has(b.isbn)).map(b=>makeBook(b,{}));
    const years=[...new Set([Number(currentYear),...dated.map(b=>b.year)])].sort((a,b)=>b-a);
    return {dated,undated,years};
  }
  function yearlyTotals(data) {
    return data.years.map(year=>{
      const books=data.dated.filter(b=>b.year===year).sort(readingOrder);
      const counted=books.filter(b=>pages(b.page_count));
      return {year,books,counted,total:counted.reduce((sum,b)=>sum+b.page_count,0)};
    }).filter(row=>row.books.length);
  }
  function titleCase(value) {
    const small=new Set(['a','an','the','and','but','or','nor','for','so','yet','as','at','by','in','of','on','to','up','via']);
    const words=value.trim().split(/\s+/), allUpper=value===value.toUpperCase();
    function capitalize(part) {
      if(!part)return part;
      const lower=part.toLowerCase();
      if(!allUpper&&(/^[A-Z]{2,4}$/.test(part)||/[a-z][A-Z]/.test(part)))return part;
      return lower.charAt(0).toUpperCase()+lower.slice(1);
    }
    return words.map((word,i)=>{
      if(i>0&&i<words.length-1&&small.has(word.toLowerCase()))return word.toLowerCase();
      return word.split('-').map((p,j)=>j>0&&small.has(p.toLowerCase())?p.toLowerCase():capitalize(p)).join('-');
    }).join(' ');
  }
  function paint(node,color) {
    const L=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255)
      .map(v=>v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4))
      .reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
    node.style.setProperty('--book-color',color);
    node.style.setProperty('--ink',L>.179?'#000':'#fff');
  }
  function element(tag,className,text) {
    const node=document.createElement(tag);if(className)node.className=className;
    if(text!==undefined)node.textContent=text;return node;
  }
  function fitTitle(label,title,author) {
    const t=element('span','rj-title-text',title);label.append(t);
    const within=node=>{const area=label.getBoundingClientRect();return [...node.getClientRects()].every(r=>
      r.left>=area.left-2&&r.right<=area.right+2&&r.top>=area.top-2&&r.bottom<=area.bottom+2)};
    const fits=()=>within(t)&&t.getClientRects().length<=2&&label.scrollWidth<=label.clientWidth+1&&label.scrollHeight<=label.clientHeight+1;
    for(let size=13;size>=11&&!fits();size--)label.style.fontSize=size+'px';
    if(!fits()) {
      const chars=Array.from(title);
      while(chars.length&&!fits()){chars.pop();t.textContent=chars.join('').trimEnd()+'…';}
    }
    if(!author)return;
    const single=t.getClientRects().length<=1, br=single?element('br'):null;
    const a=element('span','rj-author',(single?'':' · ')+author);
    if(br)label.append(br);label.append(a);
    if(!within(t)||!within(a)||label.scrollWidth>label.clientWidth+1||label.scrollHeight>label.clientHeight+1){a.remove();if(br)br.remove();}
  }
  function render(data,selected,chooser,shelves,count,root) {
    const books=selected==='undated'?data.undated:data.dated.filter(b=>b.year===Number(selected)).sort(readingOrder);
    shelves.replaceChildren();root.hidden=false;count.textContent=books.length+' read';
    if(!books.length)shelves.append(element('p','rj-empty','No dated books on the shelf yet.'));
    for(const [i,book] of books.entries()) {
      const full=book.title||'',title=titleCase(full.split(':')[0].split('(')[0].trim()||full),h=hash(book.isbn);
      const slot=element('div','rj-slot'),spine=element('a','rj-spine'),label=element('span','rj-title');
      slot.setAttribute('role','listitem');
      slot.style.setProperty('--w',(Math.min(60,Math.max(43,Math.ceil(title.length/24)*17+19))+h%5)+'px');
      spine.href=book.href;spine.setAttribute('aria-label',labelFor(full,book.author));
      spine.style.setProperty('--h',(Math.min(268,Math.max(194,title.length>26?248:195)+h%17))+'px');
      spine.style.setProperty('--delay',Math.min(i*18,180)+'ms');
      paint(spine,book.color);spine.append(label);slot.append(spine);shelves.append(slot);
      fitTitle(label,title,book.author);
    }
  }
  function renderRibbon(data) {
    const section=document.getElementById('rj-pages'),list=document.getElementById('rj-page-years');
    if(!section||!list)return;
    const rows=yearlyTotals(data),max=Math.max(1,...rows.map(r=>r.total)),fmt=new Intl.NumberFormat('en-CA');
    list.replaceChildren();section.hidden=!rows.length;
    for(const row of rows) {
      const item=element('div');item.setAttribute('role','listitem');
      const header=element('div','rj-page-heading');
      header.append(element('span','rj-page-year',String(row.year)),element('span','rj-page-total',fmt.format(row.total)+' pages'));
      item.append(header);
      if(row.total){
        const bar=element('div','rj-page-bar');bar.style.width=(100*row.total/max)+'%';bar.setAttribute('aria-label',row.year+' reading ribbon');
        for(const book of row.counted){
          const segment=element('a','rj-page-segment');segment.href=book.href;
          const label=labelFor(book.title,book.author)+' — '+fmt.format(book.page_count)+' pages';
          segment.setAttribute('aria-label',label);segment.title=label;segment.style.flex=book.page_count+' 1 0px';
          paint(segment,book.color);bar.append(segment);
        }
        item.append(bar);
      }
      if(row.counted.length<row.books.length)item.append(element('p','rj-page-note',row.counted.length?row.counted.length+' of '+row.books.length+' books have page counts':'Page counts unavailable'));
      else if(row.counted.some(b=>b.page_status==='conflict'))item.append(element('p','rj-page-note','Some edition page counts are awaiting verification.'));
      list.append(item);
    }
  }
  async function start(){
    const root=document.getElementById('rj-journal'),chooser=document.getElementById('rj-year'),shelves=document.getElementById('rj-shelves'),count=document.getElementById('rj-count');if(!root||!chooser||!shelves||!count)return;
    const gallery=new Map();
    for(const item of document.querySelectorAll('.bookshelf__item')){
      const link=item.querySelector('a[href*="/books/"]'),cover=item.querySelector('img');
      if(!link)continue;
      const isbn=isbnKey(new URL(link.href).pathname.split('/').filter(Boolean).pop());
      if(!isbn)continue;
      const title=item.querySelector('.bookshelf__title')?.textContent.trim()||'',author=item.querySelector('.bookshelf__author')?.textContent.trim()||'';
      if(cover)cover.alt=labelFor(title,author);
      gallery.set(isbn,{isbn,title,author,href:link.href,cover:cover?.src||''});
    }
    let live=[];
    try{live=JSON.parse(document.getElementById('reading-calendar-data').textContent).months.flatMap(m=>m.books||[]);}catch(_){}
    const template=document.getElementById('rj-years');
    const annual=[...(template?.content.querySelectorAll('[data-rj-year]')||[])].map(g=>({year:g.dataset.rjYear,books:[...g.querySelectorAll('img')].map(i=>({title:i.alt,cover:i.src}))}));
    const current=new Date().getFullYear(),url=root.dataset.manifest,cacheKey='rj-manifest-v1:'+url;
    let cached;
    try{cached=JSON.parse(localStorage.getItem(cacheKey)||'null');}catch(_){}
    let data;
    function apply(manifest){
      const previously=chooser.value||String(current);data=model(gallery,live,annual,manifest,current);
      const options=[...data.years.map(String),...(data.undated.length?['undated']:[])];
      chooser.replaceChildren(...options.map(y=>{const o=element('option',null,y==='undated'?'Undated':y);o.value=y;return o;}));
      chooser.value=options.includes(previously)?previously:String(current);
      render(data,chooser.value,chooser,shelves,count,root);renderRibbon(data);
    }
    chooser.addEventListener('change',()=>{if(data)render(data,chooser.value,chooser,shelves,count,root);});
    if(cached?.schema===1)apply(cached);
    if(!url){if(!data)apply(null);return;}
    try{
      const signal=AbortSignal.timeout ? AbortSignal.timeout(4500) : undefined;
      const response=await fetch(url,{signal,credentials:'omit'});
      if(!response.ok)throw Error('Manifest unavailable');
      const manifest=await response.json();
      if(manifest?.schema!==1 || !Array.isArray(manifest.reads) || !manifest.editions)throw Error('Invalid manifest');
      try{localStorage.setItem(cacheKey,JSON.stringify(manifest));}catch(_){}
      apply(manifest);
    }catch(_){if(!data)apply(null);}
  }
  if(typeof module!=='undefined'&&module.exports){module.exports={isbnKey,originalCover,model,yearlyTotals};return;}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
