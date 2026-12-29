/* oxlint-disable unicorn/prefer-string-starts-ends-with eslint/no-unused-vars unicorn/no-useless-fallback-in-spread eslint/no-control-regex unicorn/no-useless-spread eslint/no-unused-expressions -- código copiado do jornada.html sem mudar a lógica */
// Exportações da Escala: Excel (.xlsx), PDF das escalas gerais e relatório de justificativas.
// Vêm do jornada.html sem mudar nenhuma regra. Cada chamada monta as funções com o estado do momento
// (mês, período, filtros e linhas avaliadas EV).
export function criarExporta(X, M, EV, banner) {
const { VIG, FIM, ANC, TOL, COD, WORK, REST, AUS, DEFC, p2, dn, ds, wd, br, brs, mins, tt, hm, fx, eom, addM, ymAdd, WDN, MN, MESES, cicOf, empOf, noMes, isFer, HQ0, semAc, HQL, lstAc, hqSug, tipoHq, hqAplica, hqDe, hor, offOf, turDia, turObrig, turAsk, horAsk, turCic, turHs, turBtns, codVis, ajVal, slot, ausDe, base, turnoH, hqDia, horDia, cicCheck, cicStats, rawP, punches, work, timeline, evalEmp0, evalEmp, gsigNovo, rng, banco, chp, ehFolg, BASES, HOJE, nrm, sid, TIPOS, OFFS, PRES, PADRAO, tkey, tipoDe, cfgTipo, baseDe, grupoDe, tiposCad, iniKey, iniEq, offIni, posDe, ehFora, gIdx, comAjuste, sigCopia, gravaFaltantes, syncCad, montaEmp, grupoEmp, DADOS_ESCALA, FV, fOk, setorOf, ehAdm, respOf, filtered, sobBuild, sobHas, cfKey, cfGrupos, cfMembros, cfSig, cfSnap, cfNovo, cfDiff, cfEstado, nomeDe, ehT16, eqJunta, gk, nomeCurto, feriasRuns, tamEsp, incompletas, vazio, FUNC_COORD, fgIs, fgStat, sbFaixas, previsto, cpDia, REGRAS, colRows, colVal, dMin, hDia, hqCarga, hPer, hTur, hqDias, horPdf, horTxt, dhFer, dhCls, dhTit, dhLbl, empC, TOLC, setSOB, resetCFS } = M
const S = X.S, mes = X.mes, PER = X.PER
const CORES={BR:['FFFFFF','FFFFFF'],T:['CFEEDB','0F5132'],ST:['8FD19E','0F3D24'],F:['FFD84D','4A3A00'],SA:['FFE98A','4A3A00'],AR:['D6246E','FFFFFF'],FO:['FFF0E0','B45309'],FC:['1E6FD9','FFFFFF'],FB:['BFE3F2','0B4F6C'],FE:['6D3FC0','FFFFFF'],TF:['E6DCFA','4B2A96'],SB:['FFFFFF','000000'],FER:['0B8F9C','FFFFFF'],AF:['55555C','FFFFFF'],FJ:['E8710A','FFFFFF'],FI:['C00000','FFFFFF'],DES:['E5E5E5','6B6B6B']};
const crcT=(()=>{const t=[];for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c>>>0}return t})();
const crc32=b=>{let c=0xFFFFFFFF;for(let i=0;i<b.length;i++)c=crcT[(c^b[i])&255]^(c>>>8);return(c^0xFFFFFFFF)>>>0};
function zipar(arqs){const enc=new TextEncoder(),P=[],C=[];let off=0;
  const u16=v=>[v&255,v>>8&255],u32=v=>[v&255,v>>8&255,v>>16&255,v>>24&255];
  for(const f of arqs){const nome=enc.encode(f.nome),d=enc.encode(f.dados),crc=crc32(d);
    const lh=[0x50,0x4b,3,4,...u16(20),...u16(0x0800),...u16(0),...u16(0),...u16(0x21),...u32(crc),...u32(d.length),...u32(d.length),...u16(nome.length),...u16(0)];
    P.push(new Uint8Array(lh),nome,d);
    C.push(new Uint8Array([0x50,0x4b,1,2,...u16(20),...u16(20),...u16(0x0800),...u16(0),...u16(0),...u16(0x21),...u32(crc),...u32(d.length),...u32(d.length),...u16(nome.length),...u16(0),...u16(0),...u16(0),...u16(0),...u32(0),...u32(off)]),nome);
    off+=lh.length+nome.length+d.length}
  let tc=0;for(const c of C)tc+=c.length;
  const fim=new Uint8Array([0x50,0x4b,5,6,...u16(0),...u16(0),...u16(arqs.length),...u16(arqs.length),...u32(tc),...u32(off),...u16(0)]);
  return new Blob([...P,...C,fim],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})}
const xe=v=>String(v).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,'');
const xcol=i=>{let s='';for(i++;i>0;i=Math.floor((i-1)/26))s=String.fromCharCode(65+(i-1)%26)+s;return s};
function xlsxMes(){const R=rng(mes),days=[];for(let n=R.ma;n<=R.mb;n++)days.push(n);
  const cods=Object.keys(CORES),sid=c=>4+cods.indexOf(c);
  const styles=`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="${3+cods.length}"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="10"/><name val="Calibri"/></font>${cods.map(c=>`<font><b/><sz val="10"/><color rgb="FF${CORES[c][1]}"/><name val="Calibri"/></font>`).join('')}</fonts><fills count="${3+cods.length}"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF711622"/></patternFill></fill>${cods.map(c=>`<fill><patternFill patternType="solid"><fgColor rgb="FF${CORES[c][0]}"/></patternFill></fill>`).join('')}</fills><borders count="2"><border/><border><left style="thin"><color rgb="FFBBBBBB"/></left><right style="thin"><color rgb="FFBBBBBB"/></right><top style="thin"><color rgb="FFBBBBBB"/></top><bottom style="thin"><color rgb="FFBBBBBB"/></bottom></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="${4+cods.length}"><xf/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf fontId="0" borderId="1" applyBorder="1"/><xf fontId="2" borderId="1" applyFont="1" applyBorder="1"/>${cods.map((c,i)=>`<xf fontId="${3+i}" fillId="${3+i}" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf>`).join('')}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`;
  const cel=(r,c,v,s)=>{const ref=xcol(c)+r;return v===''||v==null?`<c r="${ref}" s="${s}"/>`:typeof v==='number'?`<c r="${ref}" s="${s}"><v>${v}</v></c>`:`<c r="${ref}" s="${s}" t="inlineStr"><is><t xml:space="preserve">${xe(v)}</t></is></c>`};
  const cab=['Matrícula','Nome','Base','Tipo','Equipe','Supervisor','Coordenador','Ciclo','Horário',...days.map(n=>WDN[wd(n)]+' '+brs(n)),'Trabalhados','Repousos','Mínimo','Domingos','Máx. seq.','Alertas','Confirmação'],nf=9;
  const lin=[`<row r="1" ht="30" customHeight="1">${cab.map((v,i)=>cel(1,i,v,1)).join('')}</row>`];let r=2;
  for(const o of EV){const e=o.e,v=[e.mat,e.nome,e.base,String(e.tpe||'').toUpperCase(),e.equipe,e.sup||'',e.coord||'',noMes(e).ciclo,horTxt(e)];
    let h=v.map((x,i)=>cel(r,i,x,2)).join('');days.forEach((n,i)=>{const c=codVis(e,n,o.codes[n]),tu=turDia(e,n,o.codes[n]);h+=cel(r,nf+i,tu?c+' '+tu.txt:c,CORES[c]?sid(c):2)});
    const t=[o.trab,o.rep,o.min,o.dom,o.seq,o.al.filter(x=>x.sev!=='i').map(x=>x.quando+' '+x.txt).join(' | '),({c:'Confirmada',x:'Alterada após confirmar',p:'Pendente'})[cfEstado(gk(e)).s]];t.forEach((x,i)=>h+=cel(r,nf+days.length+i,x,2));
    lin.push(`<row r="${r}">${h}</row>`);r++}
  const W=[10,34,16,14,16,26,26,11,30,...days.map(()=>6),11,10,8,9,9,60,22];
  const ns='xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"';
  const sh1=`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet ${ns}><sheetViews><sheetView workbookViewId="0"><pane xSplit="2" ySplit="1" topLeftCell="C2" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols>${W.map((w,i)=>`<col min="${i+1}" max="${i+1}" width="${w}" customWidth="1"/>`).join('')}</cols><sheetData>${lin.join('')}</sheetData><autoFilter ref="A1:${xcol(cab.length-1)}${Math.max(1,r-1)}"/></worksheet>`;
  const leg=[`<row r="1">${cel(1,0,'Código',1)}${cel(1,1,'Significado',1)}</row>`,...cods.map((c,i)=>`<row r="${i+2}">${cel(i+2,0,c,sid(c))}${cel(i+2,1,COD[c]||c,2)}</row>`)].join('');
  const sh2=`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet ${ns}><cols><col min="1" max="1" width="10" customWidth="1"/><col min="2" max="2" width="40" customWidth="1"/></cols><sheetData>${leg}</sheetData></worksheet>`;
  const H='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  return zipar([
    {nome:'[Content_Types].xml',dados:H+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'},
    {nome:'_rels/.rels',dados:H+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'},
    {nome:'xl/workbook.xml',dados:H+'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Escala" sheetId="1" r:id="rId1"/><sheet name="Legenda" sheetId="2" r:id="rId2"/></sheets></workbook>'},
    {nome:'xl/_rels/workbook.xml.rels',dados:H+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'},
    {nome:'xl/styles.xml',dados:styles},{nome:'xl/worksheets/sheet1.xml',dados:sh1},{nome:'xl/worksheets/sheet2.xml',dados:sh2}])}
function baixa(blob,fn){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=fn;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1500)}
const mesExt=ym=>['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'][+ym.slice(5)-1]+'/'+ym.slice(0,4);
function relatorioJust(){const ks=[...new Set(EV.map(o=>gk(o.e)))].sort((a,b)=>a.localeCompare(b,'pt')),blocos=[];let nj=0,np=0;
  const lista=alt=>!alt||!alt.length?'<i>sem lista de alterações</i>':alt.map(a=>a[0]?xe(nomeDe(a[0]))+(a[1]?' · '+xe(br(a[1])):'')+': '+xe(a[2])+' → '+xe(a[3]):xe(a[3])).join('<br>');
  for(const k of ks){const r=S.tp[cfKey(k)];if(!r)continue;const J=r.jus||[],pend=cfEstado(k).s==='x'?cfDiff(k,r.snap,r.des):undefined;if(!J.length&&pend===undefined)continue;if(!J.length&&cfEstado(k).s!=='x')continue;
    nj+=J.length;if(pend!==undefined&&cfEstado(k).s==='x')np++;
    blocos.push(`<table><caption>${xe(k)} <small>${({c:'✔ escala confirmada',x:'alterada após confirmação',p:'pendente de confirmação'})[cfEstado(k).s]}</small></caption><thead><tr><th style="width:62px">Data</th><th style="width:110px">Usuário</th><th style="width:30%">Justificativa</th><th>Alterações</th></tr></thead><tbody>`
      +J.map(j=>`<tr><td>${xe(br(j.em))}</td><td>${xe(j.por||'')}</td><td class="l">${xe(j.txt)}</td><td class="l">${lista(j.alt)}</td></tr>`).join('')
      +(cfEstado(k).s==='x'?`<tr class="pd"><td colspan="2">Aguardando justificativa</td><td class="l">—</td><td class="l">${lista(pend)}</td></tr>`:'')+'</tbody></table>')}
  if(!blocos.length){banner('Nenhuma justificativa registrada em '+mesExt(mes)+' para o filtro atual.');return}
  const html=`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Justificativas ${xe(mes)}</title><style>
@page{size:A4 landscape;margin:10mm}*{box-sizing:border-box}body{font:10px/1.3 Arial,Helvetica,sans-serif;color:#1c1c1c;margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
header{border-bottom:3px solid #711622;margin-bottom:8px;padding-bottom:4px}header b{font-size:14px;color:#711622}header span{display:block;color:#555;margin-top:2px}
table{border-collapse:collapse;width:100%;margin-bottom:12px;page-break-inside:auto;table-layout:fixed}caption{text-align:left;font-weight:bold;font-size:11px;padding:3px 0}caption small{font-weight:normal;color:#555}
th,td{border:1px solid #bbb;padding:3px 5px;vertical-align:top;text-align:left}th{background:#711622;color:#fff;font-size:9px;text-align:center}tr{page-break-inside:avoid}td.l{word-wrap:break-word}tr.pd td{background:#fbeedd;color:#7a4a00}
</style></head><body><header><b>CGB Energia · Relatório de justificativas da escala — ${xe(mesExt(mes))}</b><span>${xe(escopoTxt())} · ${nj} justificativa(s)${np?' · '+np+' equipe(s) aguardando justificativa':''} · gerado em ${br(HOJE)}</span></header>${blocos.join('')}</body></html>`;
  const f=document.createElement('iframe');f.style.cssText='position:fixed;left:-20000px;top:0;width:1047px;height:800px;border:0';document.body.appendChild(f);
  const d=f.contentWindow.document;d.open();d.write(html);d.close();
  setTimeout(()=>{try{f.contentWindow.focus();f.contentWindow.print()}catch(e){banner('Não foi possível abrir a impressão: '+(e.message||e))}setTimeout(()=>f.remove(),60000)},300)}
function escopoTxt(){const L=[];for(const[id,t]of[['fBase','Base'],['fSetor','Setor'],['fGer','Gerente'],['fCoord','Coordenador/Responsável'],['fSup','Supervisor'],['fFunc','Função'],['fTipo','Tipo'],['fEq','Equipe']]){const v=FV(id);if(v.length)L.push(t+': '+v.map(x=>id==='fTipo'?String(x).toUpperCase():x).join(', '))}if(PER)L.unshift('Período: '+br(PER.ini)+' a '+br(PER.fim));if(String(X.f.busca||'').trim())L.push('Busca: '+String(X.f.busca||'').trim());return L.length?L.join(' · '):'Todas as bases, equipes e supervisores'}
const ferDe=(n,bs)=>S.fer.find(f=>f.data===ds(n)&&(f.base==='Todas'||bs.includes(f.base)));
const pdfTh=(n,bs,R)=>{const f=ferDe(n,bs);return`<th class="${pdfDh(n,bs)}${n<R.a||n>R.b?' pre':''}"${f?` data-fer="${xe(ds(n).slice(8)+'/'+ds(n).slice(5,7)+' '+(f.desc||'Feriado')+' ('+(f.base==='Todas'?'todas as bases':f.base)+')')}"`:''}>${WDN[wd(n)].slice(0,1)}<br>${+ds(n).slice(8)}</th>`};
/* Legenda do rodapé de cada página do PDF: só os códigos, cores de cabeçalho e feriados que aparecem naquela página */
function pdfLegPag(el){const cs=new Set();el.querySelectorAll('td.c').forEach(td=>{const m=/\bc-([A-Z]+)\b/.exec(td.className);if(m&&td.textContent.trim())cs.add(m[1])});
  const tus=[...new Set([...el.querySelectorAll('td[data-tu]')].map(x=>x.dataset.tu))].sort(),sob=!!el.querySelector('sup.sob'),hd=['sab','dom','fer'].filter(c=>el.querySelector('th.'+c)),fe=[...new Set([...el.querySelectorAll('th[data-fer]')].map(x=>x.dataset.fer))].sort((a,b)=>a.slice(3,5).localeCompare(b.slice(3,5))||a.localeCompare(b));
  const cod=Object.keys(CORES).filter(c=>cs.has(c)),HD={sab:'<span><i class="hsab">S</i> Sábado</span>',dom:'<span><i class="hdom">D</i> Domingo</span>',fer:'<span><i class="hfer">F</i> Feriado</span>'};let h='';
  if(cod.length||sob)h+='<div class="leg"><b>Legenda:</b>'+cod.map(c=>`<span><i class="c c-${c}">${c}</i> ${xe(COD[c]||c)}</span>`).join('')+(sob?'<span><i class="sobl">S</i> Sobreaviso previsto</span>':'')+'</div>';
  if(tus.length)h+='<div class="leg"><b>Turnos do plantão:</b>'+tus.map(x=>{const[a,t]=x.split('|');return`<span><i class="c c-T">${xe(a)}</i> ${xe(t)}</span>`}).join('')+'</div>';
  if(hd.length)h+='<div class="leg"><b>Cabeçalho:</b>'+hd.map(c=>HD[c]).join('')+'</div>';
  if(fe.length)h+='<div class="leg"><b>Feriados:</b>'+fe.map(x=>`<span><i class="hfer">${xe(x.slice(0,5))}</i> ${xe(x.slice(6))}</span>`).join('')+'</div>';
  return h}
/* Monta as páginas do PDF (A4 deitado, 277 x 190 mm) para pôr a legenda no rodapé de cada uma; tabela maior que a página continua na seguinte */
function pdfPaginar(d){const B=d.body,H=705,blocks=[];
  for(const x of [...B.children]){if(x.tagName!=='SECTION'){x.dataset.cab=1;blocks.push({el:x,brk:false});continue}
    let first=true,head=[];for(const c of [...x.children]){if(c.tagName==='H2'||c.classList.contains('sub')){head.push(c);continue}
      const g=d.createElement('div');head.forEach(h=>g.appendChild(h));head=[];g.appendChild(c);blocks.push({el:g,brk:first});first=false}
    if(head.length){const g=d.createElement('div');head.forEach(h=>g.appendChild(h));blocks.push({el:g,brk:first})}}
  B.innerHTML='';let pg,pc,pl;
  const novo=()=>{pg=d.createElement('div');pg.className='pg';pc=d.createElement('div');pc.className='pgc';pl=d.createElement('div');pl.className='pgl';pg.append(pc,pl);B.appendChild(pg)};
  const temC=()=>[...pc.children].some(c=>!c.dataset.cab);   // a página já tem conteúdo além do cabeçalho do relatório
  const cabe=()=>{pl.innerHTML=pdfLegPag(pc);return pc.offsetHeight+pl.offsetHeight<=H};
  novo();
  for(const b of blocks){if(b.brk&&temC())novo();
    pc.appendChild(b.el);if(cabe())continue;pc.removeChild(b.el);
    if(temC()){cabe();novo();pc.appendChild(b.el);if(cabe())continue;pc.removeChild(b.el)}
    const t=b.el.querySelector('table');if(!t||!t.tBodies[0]){pc.appendChild(b.el);continue}
    const rows=[...t.tBodies[0].rows];t.tBodies[0].innerHTML='';const modelo=t.cloneNode(true);let tb=t.tBodies[0];pc.appendChild(b.el);
    for(const r of rows){tb.appendChild(r);if(cabe())continue;tb.removeChild(r);cabe();novo();
      const t2=modelo.cloneNode(true);if(t2.caption)t2.caption.insertAdjacentHTML('beforeend',' <small>(continuação)</small>');pc.appendChild(t2);tb=t2.tBodies[0];tb.appendChild(r);cabe()}}
  cabe()}
const pdfDh=(n,bs)=>ferDe(n,bs)?'fer':wd(n)===6?'dom':wd(n)===5?'sab':'';
function resumoSup(T,days,R){const ks=[...T.keys()].filter(k=>!ehAdm(T.get(k)[0].e)).sort((a,b)=>a.localeCompare(b,'pt'));if(!ks.length)return'';
  const TRAB=new Set(['T','TF']),
  cel=(L,n)=>{const cs=L.map(o=>o.codes[n]).filter(Boolean),pre=n<R.a||n>R.b?' pre':'';let c='';
    if(cs.some(x=>TRAB.has(x)))c='T';else if(cs.length){const q={};for(const x of cs)q[x]=(q[x]||0)+1;c=Object.keys(q).sort((x,y)=>q[y]-q[x])[0]}
    return c?`<td class="c c-${xe(c)}${pre}">${xe(c)}</td>`:`<td class="c${pre}"></td>`};
  const lin=ks.map(k=>`<tr><td class="nm">${xe(k)}</td>${days.map(n=>cel(T.get(k),n)).join('')}</tr>`).join('');
  return`<table class="res"><caption>Resumo das equipes <small>T = alguém da equipe trabalha no dia · nos demais dias, o código da equipe (F, FE, FER...)</small></caption><thead><tr><th class="nm">Equipe</th>${days.map(n=>pdfTh(n,ks.flatMap(x=>T.get(x).map(o=>o.e.base)),R)).join('')}</tr></thead><tbody>${lin}</tbody></table>`}
/* Horário de cada colaborador no PDF e no Excel: um horário só (quadro de horários), com a saída da sexta quando é mais cedo */
function quadroPdf(){const cnt=new Map(),k=o=>{const e=noMes(o.e);return e.hq||('tp|'+e.tpe+'|'+[e.h1,e.h2,e.h3,e.h4].join()+'|'+e.ciclo)};
  for(const o of EV)cnt.set(k(o),(cnt.get(k(o))||0)+1);
  const G={s:[],c:[],r:[],o:[]};for(const q of HQL())(G[q.k]||G.s).push({q,n:cnt.get(q.id)||0});
  for(const[key,n]of cnt)if(key.startsWith('tp|')){const o=EV.find(x=>k(x)===key);G.o.push({e:noMes(o.e),n})}
  const ig='<span class="ig">igual</span>',pes=n=>`<td class="n">${n||'<span class="ig">–</span>'}</td>`;
  const lin=(nome,h,sx,dia,sem,n)=>`<tr><td class="nm">${xe(nome)}</td><td>${h[0]}</td><td>${h[1]}–${h[2]}</td><td>${h[3]}</td><td>${sx}</td><td>${dia}</td><td>${sem}</td>${pes(n)}</tr>`;
  const tur=(nome,h,dia,sem,n)=>`<tr><td class="nm">${xe(nome)}</td><td colspan="4"><b>1º turno</b> ${h[0]}–${h[1]} &nbsp;·&nbsp; <b>2º turno</b> ${h[2]}–${h[3]}</td><td>${dia}</td><td>${sem}</td>${pes(n)}</tr>`;
  const row=({q,e,n})=>{if(e)return lin(String(e.tpe||'').toUpperCase(),[e.h1,e.h2,e.h3,e.h4],'–',hm(hDia([e.h1,e.h2,e.h3,e.h4])/60),'ciclo '+xe(e.ciclo),n);
    const d=hDia(q.h),f=q.sx?hDia([q.h[0],q.h[1],q.h[2],q.sx]):d;
    if(q.tu)return tur(q.nome,q.h,hm(dMin(q.h[0],q.h[1])/60)+' por turno',q.k==='r'?'12x36':'conforme o ciclo',n);
    if(q.k==='s')return lin(q.nome,q.h,q.sx||ig,hm(d/60)+(q.sx?' <span class="ig">(sex '+hm(f/60)+')</span>':''),hm((4*d+f)/60),n);
    return lin(q.nome,q.h,'–',hm(d/60),'conforme o ciclo',n)};
  const grp=(t,L)=>L.length?`<tr class="gr"><td colspan="8">${t}</td></tr>`+L.map(row).join(''):'';
  return`<section><h2>Quadro de horários</h2><p class="sub">Base de consulta dos horários de jornada. Pessoas = colaboradores deste relatório em cada horário.</p>
  <table class="qh2"><colgroup><col style="width:30%"><col style="width:8%"><col style="width:12%"><col style="width:10%"><col style="width:10%"><col style="width:13%"><col style="width:10%"><col style="width:7%"></colgroup>
  <thead><tr><th class="nm">Horário</th><th>Entrada</th><th>Intervalo</th><th>Saída<br>seg a qui</th><th>Saída<br>sexta</th><th>Horas por dia</th><th>Horas por semana</th><th>Pessoas</th></tr></thead><tbody>
  ${grp('Segunda a sexta · sábado e domingo de folga',G.s)}${grp('Plantão · dias de trabalho e de folga conforme o ciclo da equipe',G.c)}${grp('12x36 · um dia de trabalho, um de descanso',G.r)}${grp('Outros · horário do tipo de equipe',G.o)}</tbody></table></section>`}
function relatorioPdf(){setSOB(sobBuild());const R=rng(mes),days=[];for(let n=R.a;n<=R.b;n++)days.push(n);
  if(!EV.length){banner('Nenhum empregado neste filtro para o relatório.');return}
  const S2=new Map();for(const o of EV){const s=o.e.sup||'Sem supervisor';(S2.get(s)||S2.set(s,new Map()).get(s));const T=S2.get(s),k=gk(o.e);(T.get(k)||T.set(k,[]).get(k)).push(o)}
  const css=Object.entries(CORES).map(([c,[b,f]])=>`.c-${c}{background:#${b};color:#${f}}`).join('');
  const sups=[...S2.keys()].sort((a,b)=>a.localeCompare(b,'pt'));
  const corpo=sups.map(s=>{const T=S2.get(s),tot=[...T.values()].reduce((a,l)=>a+l.length,0),cd=[...new Set([...T.values()].flat().map(o=>o.e.coord).filter(Boolean))].join(', ');
    return`<section><h2>Supervisor: ${xe(s)}</h2><p class="sub">${xe(mesExt(mes))} · ${tot} colaborador(es) em ${T.size} equipe(s)${cd?' · Coordenação: '+xe(cd):''}</p>`+[...T.keys()].sort((a,b)=>a.localeCompare(b,'pt')).map(k=>{const L=[...T.get(k)].sort((a,b)=>(a.e.funcao||'').localeCompare(b.e.funcao||'','pt')||a.e.nome.localeCompare(b.e.nome,'pt')),e0=L[0].e;   // dentro da equipe: por função e depois por nome
      return`<table><caption>${xe(k)} <small>${xe(String(e0.tpe||'').toUpperCase())} · ciclo ${xe([...new Set(L.map(o=>noMes(o.e).ciclo))].join(', '))} · ${({c:'✔ escala confirmada',x:'alterada após confirmação',p:'pendente de confirmação'})[cfEstado(k).s]}</small></caption><thead><tr><th class="nm">Colaborador</th><th class="hr">Horário</th>${days.map(n=>pdfTh(n,L.map(o=>o.e.base),R)).join('')}<th>Trab.</th><th>Rep.</th></tr></thead><tbody>${L.map(o=>`<tr><td class="nm">${xe(o.e.nome)}${o.e.funcao?`<small class="fn">${xe(o.e.funcao)}</small>`:""}</td><td class="hr">${horPdf(o.e)}</td>${days.map(n=>{const c=codVis(o.e,n,o.codes[n]),tu=turDia(o.e,n,o.codes[n]);return`<td class="c c-${xe(c)}${n<R.a||n>R.b?' pre':''}"${tu?` data-tu="${xe(tu.ab+'|'+tu.txt)}"`:''}>${xe(tu?tu.ab:c)}${sobHas(o.e.mat,ds(n))?'<sup class="sob">S</sup>':''}</td>`}).join('')}<td class="n">${o.trab}</td><td class="n">${o.rep}</td></tr>`).join('')}</tbody></table>`}).join('')+resumoSup(T,days,R)+'</section>'}).join('');
  const BS=[...new Set(EV.map(o=>o.e.base))],FL=S.fer.filter(f=>{const n=dn(f.data);return n>=R.a&&n<=R.b&&(f.base==='Todas'||BS.includes(f.base))}).sort((a,b)=>a.data.localeCompare(b.data));
  const leg=Object.keys(CORES).map(c=>`<span><i class="c c-${c}">${c}</i> ${xe(COD[c]||c)}</span>`).join('')+'<span><i class="sobl">S</i> Sobreaviso previsto</span>'+(EV.some(o=>o.e.tA||(cicOf(o.e)||{}).tA)?'<span><i class="c c-T">07</i> Plantão: hora de entrada do turno (ex.: 07 = 07:00–15:00, 15 = 15:00–23:00)</span>':'')
    +'</div><div class="leg"><b>Cabeçalho dos dias:</b><span><i class="hsab">S</i> Sábado</span><span><i class="hdom">D</i> Domingo</span><span><i class="hfer">F</i> Feriado</span>'
    +(FL.length?'</div><div class="leg"><b>Feriados do mês:</b>'+FL.map(f=>`<span><i class="hfer">${xe(f.data.slice(8))}/${xe(f.data.slice(5,7))}</i> ${xe(f.desc||'Feriado')} (${f.base==='Todas'?'todas as bases':xe(f.base)})</span>`).join(''):'');
  const html=`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Escala ${xe(mes)}</title><style>
@page{size:A4 landscape;margin:10mm}*{box-sizing:border-box}body{font:9px/1.25 Arial,Helvetica,sans-serif;color:#1c1c1c;margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
header{border-bottom:3px solid #711622;margin-bottom:6px;padding-bottom:4px}header b{font-size:14px;color:#711622}header span{display:block;color:#555;margin-top:2px}
.pg{height:712px;display:flex;flex-direction:column;page-break-after:always;overflow:hidden}.pg:last-child{page-break-after:auto}.pgl{margin-top:auto;border-top:1px solid #ccc;padding-top:2px}.pgl .leg{margin-top:2px}h2{font-size:13px;margin:6px 0 0;color:#711622}.sub{margin:2px 0 6px;color:#555}
table{border-collapse:collapse;width:100%;margin-bottom:8px;page-break-inside:avoid}caption{text-align:left;font-weight:bold;font-size:10px;padding:3px 0}caption small{font-weight:normal;color:#555}
th,td{border:1px solid #bbb;padding:1px 0;text-align:center}th{background:#711622;color:#fff;font-size:7px;font-weight:bold}th.dom{background:#1f4e79}th.sab{background:#4f7fb0}th.fer{background:#d9822b}.leg i.hsab{background:#4f7fb0;color:#fff;border-color:#4f7fb0}.leg i.hdom{background:#1f4e79;color:#fff;border-color:#1f4e79}.leg i.hfer{background:#d9822b;color:#fff;border-color:#d9822b}th.nm,td.nm{text-align:left;padding:1px 4px;width:190px;white-space:nowrap}td.n{width:24px}td.c{font-weight:bold;font-size:7.5px;width:19px}.pre{opacity:.45}
table:not(.res){table-layout:fixed}table:not(.res) th.nm{width:190px;overflow:hidden;text-overflow:ellipsis}table:not(.res) td.nm{overflow:hidden;text-overflow:ellipsis}table:not(.res) th:nth-last-child(-n+2){width:28px}th.hr{width:66px}.qh2{table-layout:fixed;width:100%;page-break-inside:auto}.qh2 th{font-size:8px;padding:4px 3px;line-height:1.2}.qh2 td{font-size:8.5px;padding:4px 5px;text-align:center}.qh2 td.nm{text-align:left;font-weight:bold;white-space:normal}.qh2 td.n{text-align:center;font-weight:bold}.qh2 tbody tr:nth-child(even):not(.gr) td{background:#f7f2f3}.qh2 tr.gr td{background:#e9dde0;color:#711622;font-weight:bold;text-align:left;font-size:8.5px;padding:5px}.qh2 tr{page-break-inside:avoid}.ig{color:#999}.qh{table-layout:fixed}.qh th.nm{width:200px}.qh td.nm{white-space:normal}td.nm small.fn{display:block;font-size:6.5px;font-weight:normal;color:#8a8a8a;line-height:1.1;margin-top:1px;letter-spacing:.2px}td.hq{font-size:7.5px;line-height:1.2;padding:2px}td.hq small{display:block;color:#711622;font-weight:bold}td.hq.dom{background:#f6e3e3}.qh th:last-child{width:44px}td.hr{font-size:7px;line-height:1.15;white-space:nowrap;padding:1px 2px}td.hr small{display:block;color:#711622;font-weight:bold;font-size:6.5px}
.res td.mx{background:#f3f3f5;color:#444;font-weight:normal;font-size:7px}.res tr.tt td{background:#e9dde0;font-weight:bold}.res td.n{width:28px}.sob{font-size:7px;color:#fff;background:#5b2a86;border-radius:50%;padding:0 3px;margin-left:1px;vertical-align:top}.leg i.sobl{background:#5b2a86;color:#fff;border-color:#5b2a86}.leg{margin-top:8px;display:flex;flex-wrap:wrap;gap:3px 12px}.leg i{font-style:normal;font-weight:bold;padding:0 4px;border:1px solid #999}${css}
</style></head><body><header><b>CGB Energia · Escala de jornada — ${xe(mesExt(mes))}</b><span>${xe(escopoTxt())} · gerado em ${br(HOJE)}</span></header>${corpo}${quadroPdf()}</body></html>`;
  const f=document.createElement('iframe');f.style.cssText='position:fixed;left:-20000px;top:0;width:1047px;height:800px;border:0';document.body.appendChild(f);
  const d=f.contentWindow.document;d.open();d.write(html);d.close();
  setTimeout(()=>{try{pdfPaginar(d)}catch(e){console.error(e)}try{f.contentWindow.focus();f.contentWindow.print()}catch(e){banner('Não foi possível abrir a impressão: '+(e.message||e))}setTimeout(()=>f.remove(),60000)},400)}
return { xlsxMes, relatorioPdf, relatorioJust, baixa }
}
