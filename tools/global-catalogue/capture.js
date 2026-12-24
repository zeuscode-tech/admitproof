// Optional operator reproduction: open the official CC0 results UI and select
// documented settings in docs/data-provenance.md. Once all table rows are loaded
// (scroll to bottom if necessary), evaluate this *read-only* DOM function.
// No requests, hidden data, cookies, login, or write actions.
(() => {
 const expect = {'period_id':'16','field':'0','continents-and-countries-ddl':'ALL','number-of-publications':'0','performance-dimension':'0','ranking-indicator':'3','sort-indicator':'p'};
 if (location.origin !== 'https://open.leidenranking.com' || !location.pathname.endsWith('/ranking/2026/list')) throw Error('Use exact publisher 2026 list');
 for (const [id,val] of Object.entries(expect)) if(document.getElementById(id)?.value!==val) throw Error('Unexpected setting: '+id);
 if(!document.getElementById('core_pubs_only')?.checked || !document.getElementById('fractional_counting')?.checked) throw Error('Select core + fractional');
 const rows = [...document.querySelectorAll('td.university')].map(td => {
   const tr=td.parentElement;
   return {rank:Number(tr.cells[0].querySelector('span')?.textContent.trim()),id:Number(td.id),p:Number(tr.cells[2].textContent.trim()),country:td.querySelector('img')?.getAttribute('src').split('/').pop().replace('.png',''),name:td.querySelector('span[data-tooltip]')?.getAttribute('data-tooltip')};
 });
 if(rows.length!==3049 || rows.some((r,i)=>r.rank!==i+1 || !Number.isInteger(r.id)||!Number.isInteger(r.p)||!r.name||!r.country)) throw Error('Expected complete publisher table, no row gaps');
 const f=s=>{let h=2166136261;for(const b of new TextEncoder().encode(s)){h^=b;h=Math.imul(h,16777619)>>>0;}return h};
 const fp=s=>f(s.normalize('NFKC').trim().replace(/\s+/g,' ')).toString(36);
 const pack=r=>[r.id,r.p,fp(r.name),r.country].join(':');
 const top=rows.slice(0,1000);
 const countries=new Set(top.map(r=>r.country));
 const supplement=rows.filter((r,i)=>!countries.has(r.country)&&rows.findIndex(t=>t.country===r.country)===i);
 const topText=top.map(pack).join(',');
 const supplText=supplement.map(r=>r.rank+':'+pack(r)).join(',');
 if(countries.size!==69||supplement.length!==53)throw Error('Publisher coverage changed; review edition, do not overwrite pinned data');
 // Write canonical texts each with one newline when saving to the two named local snapshot files; compare hashes independently.
 return {topText,supplementText:supplText,topChecksum:f(topText).toString(16),supplementChecksum:f(supplText).toString(16),topCount:top.length,supplementCount:supplement.length,editionRows:rows.length};
})()
