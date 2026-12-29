/* oxlint-disable unicorn/prefer-string-starts-ends-with eslint/no-unused-vars unicorn/no-useless-fallback-in-spread -- código copiado do jornada.html sem mudar a lógica */
// Motor de cálculo da Escala (Jornada): regras do Termo Aditivo à CCT 2026, ciclos, folga obrigatória e horas.
// Vem do jornada.html sem mudar nenhuma regra; só deixa de depender da página. O estado que muda com o uso
// (mês, período, data de hoje) é lido de X a cada chamada, e X.S guarda emps, cic, fer, aus, aj, pt, bh, tp.
export function criarMotor(X) {
const S = X.S
const VIG='2026-12-16',FIM='2028-01-15',ANC='2026-12-14',TOL=0;
const COD={BR:'Em branco (sem escala lançada)',T:'Trabalho',ST:'Sobreaviso trabalhado (jornada normal e de sobreaviso)',F:'Repouso',SA:'Sobreaviso no repouso',AR:'Trabalho em repouso',FO:'Folga obrigatória agendada',FC:'Folga compensatória',FB:'Folga baixada',FE:'Feriado',TF:'Trabalho em feriado',SB:'Sem batida',FER:'Férias',AF:'Afastamento / atestado',FJ:'Falta justificada',FI:'Falta injustificada',DES:'Desligado (após a saída)'};
const WORK=new Set(['T','AR','TF']),REST=new Set(['F','SA','FC','FB','FO']),AUS=new Set(['FER','AF','FJ','FI','SB']);
const DEFC=[{id:'12x36',nome:'12x36: 12h de trabalho e 36h de descanso (Cl. 9ª)',p:'TF',reg12:true},{id:'5x2-SD',nome:'Seg a sex, repouso sáb e dom',p:'TTTTTFF'.repeat(4)},{id:'DS-SEG',nome:'Ter a sáb, repouso dom e seg',p:'FTTTTTF'.repeat(4)},{id:'SS-ROD',nome:'Cobre domingo, domingo livre 1 vez a cada 4 semanas',p:'TTTTFFT'.repeat(3)+'TTTTTFF'},{id:'SS-QZ',nome:'Cobre domingo, domingo livre quinzenal',p:'TTTTFFTTTTTTFF'.repeat(2)},{id:'PL16-4x2',nome:'Plantão 16h: 2 manhãs (07–15), 2 tardes (15–23), 2 folgas',p:'AABBFF',tA:['07:00','15:00'],tB:['15:00','23:00'],ferT:true},{id:'PL16-6S',nome:'Plantão 16h, 6 semanas: domingo livre a cada 3 semanas, sem passar da tarde para a manhã',p:'BBBFAAFFFFBBBBBFAAAFFFBBBFAAAAAAFFAAAFFBBB',tA:['07:00','15:00'],tB:['15:00','23:00'],ferT:true},{id:'PL8-2x1',nome:'Plantão 8h: 2 dias de trabalho, 1 folga (horário do cadastro)',p:'TTF',ferT:true},{id:'PL8-4x2',nome:'Plantão 8h: 4 dias de trabalho, 2 folgas (horário do cadastro)',p:'TTTTFF',ferT:true}];
const p2=n=>String(n).padStart(2,'0');
const dn=s=>{const[y,m,d]=s.split('-').map(Number);return Date.UTC(y,m-1,d)/864e5};
const ds=n=>{const t=new Date(n*864e5);return t.getUTCFullYear()+'-'+p2(t.getUTCMonth()+1)+'-'+p2(t.getUTCDate())};
const wd=n=>((n+3)%7+7)%7;
const br=s=>s?s.slice(8,10)+'/'+s.slice(5,7)+'/'+s.slice(0,4):'';
const brs=n=>{const s=ds(n);return s.slice(8,10)+'/'+s.slice(5,7)};
const mins=t=>{if(!t)return null;const[h,m]=String(t).split(':').map(Number);return h*60+(m||0)};
const tt=m=>p2(Math.floor(((m%1440)+1440)%1440/60))+':'+p2(((m%60)+60)%60);
const hm=h=>{const s=h<0?'−':'',a=Math.round(Math.abs(h)*60);return s+Math.floor(a/60)+'h'+p2(a%60)};
const fx=h=>Math.abs(h)>1e-9?hm(h):'–';
const now=new Date();
const PONTO=false;   // a Escala do mês é só programação: batidas de ponto desligadas (ligar quando virar acompanhamento)
const eom=n=>{const t=new Date(n*864e5);return Date.UTC(t.getUTCFullYear(),t.getUTCMonth()+1,0)/864e5};
const addM=(s,k)=>{const[y,m,d]=s.split('-').map(Number);return ds(Date.UTC(y,m-1+k,d)/864e5)};
const ymAdd=(ym,k)=>addM(ym+'-01',k).slice(0,7);
const WDN=['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'],MN=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
const MESES=[];for(let ym='2026-12';ym<='2028-01';ym=ymAdd(ym,1))MESES.push(ym);
const cicOf=e=>S.cic.find(c=>c.id===e.ciclo);
const empOf=m=>S.emps.find(e=>e.mat===m);
const isFer=(n,b)=>{const s=ds(n);return S.fer.some(f=>f.data===s&&(f.base==='Todas'||f.base===b))};
/* Quadro de horários (padrões da empresa): s = seg a qui, x = sexta ('F' = folga; sem x = igual a seg a qui), t = turnos, r12 = 12x36.
   Administrativos recebem um padrão sugerido pelo setor e pela função; dá para trocar pessoa a pessoa na Escala do mês (tp/cfg 'hq|chapa'). */
/* Quadro de horários. k: 's' = seg a sex (sábado e domingo de folga), 'c' = conforme o ciclo (plantão: o ciclo decide os dias), 'r' = 12x36.
   h = [entrada, saída int., retorno, saída] ou, com tu (turnos), [início 1º, fim 1º, início 2º, fim 2º]. sx = saída na sexta, quando é mais cedo.
   set/fun = setores e trechos de função para sugerir o horário aos administrativos; pad = padrão dos administrativos. */
const HQ0=[
 {id:'adm_frota',nome:'ADM FROTA',k:'s',set:'FROTA',h:['08:00','12:00','14:00','18:30'],sx:'18:00'},
 {id:'oficina',nome:'OFICINA',k:'s',set:'FROTA',fun:'MECANIC,MANUT,SOLDADOR,LAVADOR',h:['07:00','12:00','14:00','17:30'],sx:'17:00'},
 {id:'almox',nome:'ALMOXARIFADO',k:'s',set:'ALMOXARIFADO',h:['07:00','12:00','14:00','17:30'],sx:'17:00'},
 {id:'adm',nome:'ADMINISTRATIVO / SESMT / GERE / GOMAN / GSTC',k:'s',pad:true,h:['07:30','12:00','13:30','17:30'],sx:'17:00'},
 {id:'gere',nome:'GERE',k:'s',set:'GERE',h:['08:00','12:00','13:30','18:00'],sx:'17:30'},
 {id:'gstc_com',nome:'GSTC COMERCIAL',k:'s',set:'GSTC',h:['08:00','12:00','14:00','18:30'],sx:'18:00'},
 {id:'gstc_8h',nome:'PLANTÃO 8H (MANHÃ)',k:'c',h:['08:00','12:00','14:00','18:00']},
 {id:'gstc_8h_t',nome:'PLANTÃO 8H (TARDE)',k:'c',h:['13:00','17:00','19:00','23:00']},
 {id:'gstc_16h',nome:'PLANTÃO 16H',k:'c',tu:true,h:['07:00','15:00','15:00','23:00']},
 {id:'goman',nome:'GOMAN',k:'s',set:'GOMAN',h:['07:00','12:00','14:00','17:30'],sx:'17:00'},
 {id:'asg1',nome:'AUXILIAR DE SERVIÇOS GERAIS 1',k:'s',fun:'SERVICOS GERAIS',h:['07:00','12:00','14:00','17:00']},
 {id:'asg2',nome:'AUXILIAR DE SERVIÇOS GERAIS 2',k:'s',h:['07:00','11:00','12:00','16:00']},
 {id:'asg3',nome:'AUXILIAR DE SERVIÇOS GERAIS 3',k:'s',h:['08:00','12:00','14:00','18:00']},
 {id:'asg4',nome:'AUXILIAR DE SERVIÇOS GERAIS 4',k:'s',h:['06:00','10:00','12:00','16:00']},
 {id:'vigia',nome:'VIGIA 12x36',k:'r',tu:true,fun:'VIGIA',h:['07:00','19:00','19:00','07:00']},
 {id:'campo',nome:'EQUIPES DE CAMPO (SEG A SEX)',k:'s',h:['08:00','12:00','14:00','18:00']}];
const semAc=t=>String(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toUpperCase().trim();
/* Quadro salvo antes dos nomes novos dos plantões (sem v): troca só o nome que ninguém mudou e põe o PLANTÃO 8H (TARDE). hqSalva grava com v. */
const HQV=2,HQNOME={gstc_8h:'GSTC 8 HORAS (PLANTÃO)',gstc_16h:'GSTC 16 HORAS (PLANTÃO)'};
function hqNovo(L){const p=id=>HQ0.find(q=>q.id===id),N=L.map(q=>HQNOME[q.id]===q.nome?{...q,nome:p(q.id).nome}:q);
  if(!N.some(q=>q.id==='gstc_8h_t'))N.splice(N.findIndex(q=>q.id==='gstc_8h')+1||N.length,0,p('gstc_8h_t'));return N}
/* Nome do horário com o turno, para a escolha: PLANTÃO 16H (MANHÃ) */
const hqNome=(q,tu)=>q.tu&&tu?q.nome+(tu==='B'?' (TARDE)':' (MANHÃ)'):q.nome;
/* O dia lançado guarda o nome da época: o dos plantões aparece com o nome novo */
const hqAntigo=a=>HQNOME[a.hq]===a.hn?hqNome(HQL().find(q=>q.id===a.hq)||HQ0.find(q=>q.id===a.hq),a.tu):a.hn;
const HQL=()=>{const L=S.tp.hq&&Array.isArray(S.tp.hq.L)?S.tp.hq.L.filter(q=>q&&q.id&&(Array.isArray(q.h)&&q.h.length===4)):null;return L&&L.length?((S.tp.hq.v||0)<HQV?hqNovo(L):L):HQ0},lstAc=t=>String(t||'').split(',').map(semAc).filter(Boolean);
/* Sugestão para administrativos: a regra mais específica vence (setor + função > função > setor); sem regra, o horário marcado como padrão */
function hqSug(c){if(semAc(c.tipo)!=='ADMINISTRATIVO')return null;const f=semAc(c.funcao),st=semAc(c.setor),L=HQL();let best=null,sc=0;
  for(const q of L){const a=lstAc(q.set),b=lstAc(q.fun);if(!a.length&&!b.length)continue;if(a.length&&!a.includes(st))continue;if(b.length&&!b.some(t=>f.includes(t)))continue;
    const v=(a.length?1:0)+(b.length?2:0);if(v>sc){sc=v;best=q.id}}
  return best||(L.find(q=>q.pad)||{}).id||null}
const tipoHq=(t,f)=>f.hq||(semAc(t)==='ADMINISTRATIVO'?null:/^PL16/.test(f.ciclo||'')?'gstc_16h':/^PL8/.test(f.ciclo||'')?'gstc_8h':'campo');
function hqAplica(o,q){o.hq=q?q.id:null;o.hsx=null;delete o.hd;delete o.hs;if(!q)return;
  if(q.tu){o.tA=[q.h[0],q.h[1]];o.tB=[q.h[2],q.h[3]];[o.h1,o.h2,o.h3,o.h4]=[q.h[0],q.h[1],q.h[1],q.h[1]];return}   // 12x36: 12h por dia de trabalho (o ciclo 12x36 é aplicado em montaEmp)
  [o.h1,o.h2,o.h3,o.h4]=q.h;if(q.k==='s'&&q.sx)o.hsx=q.sx}
const hqDe=e=>HQL().find(x=>x.id===e.hq)||null;
const hor=e=>{const h=[e.h1||'07:00',e.h2||'12:00',e.h3||'14:00',e.h4||'17:24'].map(mins);return{ent:h[0],sai:h[3],pm:(h[1]-h[0])+(h[3]-h[2]),int:h[2]-h[1]}};
/* A escala da pessoa muda a partir de uma data (caixa do nome): e.hist = [{ate, st, exc}] em ordem guarda como ela era até cada dia, e os
   campos da pessoa são a escala atual. 'exc' são os dias que estavam em branco e já seguem a escala seguinte. O Python (escala_prevista.py) lê igual */
const CAMPOS_HIST=['ciclo','off','h1','h2','h3','h4','hsx','hq','tA','tB','tu'],VERS=new WeakMap();
const semHist=e=>e&&e.hist?{...e,hist:null}:e;
const pesFoto=e=>Object.fromEntries(CAMPOS_HIST.map(k=>[k,e[k]??null]));
function noDia(e,n){const H=e&&e.hist;if(!H||!H.length)return e;const d=ds(n),v=H.find(x=>d<=x.ate&&!(x.exc||[]).includes(d));if(!v)return e;
  let r=VERS.get(v);if(!r||r.e!==e){r={e,o:{...e,...Object.fromEntries(CAMPOS_HIST.map(k=>[k,v.st[k]??null])),hist:null}};VERS.set(v,r)}return r.o}
/* A escala que vale na maior parte do mês aberto: horário e ciclo mostrados na linha da pessoa, no Excel e no PDF */
function noMes(e,ym){if(!(e&&e.hist&&e.hist.length))return e;const R=rng(ym||X.mes),q=new Map();for(let n=R.a;n<=R.b;n++){const o=noDia(e,n);q.set(o,(q.get(o)||0)+1)}
  return q.size?semHist([...q].sort((a,b)=>b[1]-a[1])[0][0]):e}
const offOf=e=>e.off!=null&&e.off!==''?+e.off:7*(+e.desloc||0);
/* Turno fixo de quem trabalha 12x36: A = dia (07–19), B = noite (19–07). Fica na pessoa e vale para todos os dias dela; o turno marcado num dia vence */
const turFixo=e=>(e.tu==='A'||e.tu==='B')&&cicOf(e)?.reg12&&e['t'+e.tu]?e.tu:null;
function turFixa(o,tu){delete o.tu;if(!tu||!cicOf(o)?.reg12)return o;const q=HQL().find(x=>x.k==='r'&&x.tu),h=q?q.h:['07:00','19:00','19:00','07:00'];
  if(hqDe(o)?.k!=='r'){o.tA=[h[0],h[1]];o.tB=[h[2],h[3]]}o.tu=tu;return o}
/* Turno do dia nos plantões (ciclo com manhã A e tarde B): o dia de trabalho mostra a hora de entrada do turno (07, 15...) */
function turDia(e,n,c){if(!WORK.has(c))return null;e=noDia(e,n);const a=S.aj[e.mat]?.[ds(n)];if(a&&a.sh)return null;const hd=hqDia(a,n);if(hd){const t=hd.arr;return{ab:t[0].slice(0,2),txt:t[0]+'–'+t[t.length-1],m:a.tu==='B'?'tarde':'manhã',nome:hd.q.nome}}const k=(a&&a.c&&a.tu)||turFixo(e)||slot(e,n);if(k!=='A'&&k!=='B')return null;const cy=cicOf(e),t=e['t'+k]||(cy&&cy['t'+k]);if(!t||!t[0])return null;return{ab:t[0].slice(0,2),txt:t[0]+'–'+t[t.length-1],m:cy&&cy.reg12?(k==='A'?'dia':'noite'):k==='A'?'manhã':'tarde'}}
/* ciclo com turnos (ex.: plantão 16h): o dia de trabalho sempre carrega o turno, 07 ou 15 */
const turObrig=e=>{const cy=cicOf(e);return!!(cy&&/[AB]/.test(cy.p||'')&&(e.tA||cy.tA))};
/* quem escolhe o turno ao marcar T: ciclos com turnos (plantão 16h) e vigias 12x36 (dia 07–19 ou noite 19–07) */
const turAsk=e=>turObrig(e)||(e.ciclo==='12x36'&&!!turHs(e).A&&!!turHs(e).B);
/* folguista atende várias equipes (plantão 16h, 8h, corte...): ao marcar T escolhe o horário do quadro naquele dia */
const horAsk=e=>ehFolg(e.equipe);
const turCic=e=>{const cy=cicOf(e);return!!(e.tA||e.tB||(cy&&(cy.tA||cy.tB)))};
const turHs=e=>{const cy=cicOf(e)||S.cic.find(x=>x.tA)||{};return{A:e.tA||cy.tA,B:e.tB||cy.tB}};
/* botões de turno (Manhã/Tarde) ao lado dos códigos; o código vira 'T@A' ou 'T@B' */
function turBtns(e,attr){const h=turHs(e);if(!h.A&&!h.B)return'';return['A','B'].filter(k=>h[k]).map(k=>`<button type="button" ${attr}="T@${k}" class="c-T" title="Trabalho no turno da ${k==='A'?'manhã':'tarde'} (${h[k][0]}–${h[k][h[k].length-1]})" style="width:auto;padding:0 10px">${k==='A'?'Manhã':'Tarde'} ${h[k][0].slice(0,2)}–${h[k][h[k].length-1].slice(0,2)}</button>`).join('')}
/* Sobreaviso trabalhado (ST): só uma sinalização ('st') no dia de trabalho, que continua T em todas as contas.
   Em dia que já é de trabalho nada mais muda, nem o horário; nos outros, o dia vira trabalho com o sinal */
const temST=(e,n,c)=>WORK.has(c)&&!!S.aj[e.mat]?.[ds(n)]?.st,codVis=(e,n,c)=>temST(e,n,c)?'ST':c;
const perguntaT=(e,n,k)=>k==='T'||(k==='ST'&&!WORK.has(previsto(e,n)));   // códigos que pedem o turno ou o horário do dia
function tiraST(a){const v={...a};delete v.st;return v.c?v:v.em?{em:true}:null}
function ajVal(e,n,k,a){e=noDia(e,n);const em=!!(a&&a.em);
  if(/^ST(?=$|[#@])/.test(k)){if(k==='ST'&&WORK.has(a&&a.c?a.c:base(e,n)))return{...a,st:true};return{...ajVal(e,n,'T'+k.slice(2),a),st:true}}
  if(String(k).includes('#')){const[c,r]=String(k).split('#');
  if(r==='-'){const v=ajVal(e,n,c,a);return turObrig(e)||turFixo(e)?{t:Date.now(),em,...v,c,sh:true}:v}   // sem horário no dia: fica só o código e vale o horário da pessoa; em quem tem turno, 'sh' esconde a hora
  const[hq,tu]=r.split('@'),q=HQL().find(x=>x.id===hq);if(!q)return null;const v={c,hq,hn:hqNome(q,tu),h:q.tu?(tu==='B'?[q.h[2],q.h[3]]:[q.h[0],q.h[1]]):q.h.slice(),t:Date.now(),em};if(tu)v.tu=tu;if(!q.tu&&q.sx)v.sx=q.sx;return v}   // as horas ficam no próprio dia: o Ponto Diário lê o mesmo   // folguista: horário do quadro escolhido no dia
  const[c,tu]=String(k).split('@');if(c==='BR')return{c:'BR',em};const t=tu&&turCic(e)?tu:(c==='T'&&turObrig(e)?(['A','B'].includes(slot(e,n))?slot(e,n):'A'):null);
  if(c===base(e,n)&&(!t||(turFixo(e)||slot(e,n))===t))return em?{em:true}:null;return t?{c,tu:t,t:Date.now(),em}:{c,t:Date.now(),em}}
/* O dia como vai para o banco na gravação de um dia só: ela junta com o que havia (jornada_merge), e o null apaga o que o dia não tem mais (código, horário, turno, sinal, troca) */
const ajEnvia=v=>v&&{c:null,t:null,st:null,tf:null,par:null,ant:null,antes:null,tu:null,hq:null,hn:null,h:null,sx:null,sh:null,...v};
function slot(e,n){e=noDia(e,n);const c=cicOf(e);if(!c)return null;const L=c.p.length;return c.p[(((n-dn(ANC))+offOf(e))%L+L)%L]}
const ausDe=(e,n)=>{const L=S.aus[chp(e.mat)];if(!L)return null;const d=ds(n),a=L.find(a=>d>=a.inicio&&d<=a.fim);return a?a.tipo:null};
function base(e,n){e=noDia(e,n);if(e.saida&&n>dn(e.saida))return'DES';const au=ausDe(e,n);if(au)return au;const c=cicOf(e),k=slot(e,n);if(k==null)return'?';if(k==='F')return'F';if(c.reg12)return'T';   // 12x36: o feriado já está compensado na remuneração (Cl. 9ª §3)
  if(isFer(n,e.base))return c.ferT?'TF':'FE';return'T'}
const turnoH=a=>{const h=a.map(mins);return h.length>=4?{ent:h[0],sai:h[3],pm:(h[1]-h[0])+(h[3]-h[2]),int:h[2]-h[1]}:{ent:h[0],sai:h[1],pm:((h[1]-h[0])+1440)%1440||1440,int:0}};
function hqDia(a0,n){if(!(a0&&a0.hq&&Array.isArray(a0.h)&&a0.h.length>=2))return null;const h=a0.h;return{q:{nome:hqAntigo(a0)||'Horário escolhido'},arr:h.length>=4&&wd(n)===4&&a0.sx?[h[0],h[1],h[2],a0.sx]:h}}   // horário do quadro escolhido para este dia
function horDia(e,n){e=noDia(e,n);const a0=S.aj[e.mat]?.[ds(n)],hd=hqDia(a0,n);if(hd)return turnoH(hd.arr);const k=(a0&&a0.c&&a0.tu)||turFixo(e)||slot(e,n),c=cicOf(e);if(c&&(k==='A'||k==='B')&&(e['t'+k]||c['t'+k]))return turnoH(e['t'+k]||c['t'+k]);if(wd(n)===4&&e.hsx)return hor({...e,h4:e.hsx});return hor(e)}   // sexta com saída mais cedo (quadro de horários)
function cicCheck(c){const p=c.p,L=p.length,isF=i=>p[((i%L)+L)%L]==='F';let mx=0,run=0;for(let i=0;i<2*L;i++){run=isF(i)?0:run+1;mx=Math.max(mx,Math.min(run,L))}
  let minw=7;for(let i=0;i<L;i++){let f=0;for(let j=0;j<7;j++)if(isF(i+j))f++;minw=Math.min(minw,f)}const med=[...p].filter(x=>x==='F').length/L*7;
  const g=(a,b)=>b?g(b,a%b):a,W=L/g(L,7);let dom=0;for(let o=0;o<L;o+=(L%7===0?7:1)){let r=0,best=0;for(let k=0;k<2*W;k++){r=isF(6+7*k+o)?0:r+1;best=Math.max(best,r)}dom=Math.max(dom,Math.min(best,W))}
  const okB=c.reg12||(mx<=6&&minw>=1&&med>=2-1e-9),okM=c.reg12||(okB&&dom<=3);return{mx,minw,med,dom,okB,okM,okF:c.reg12||(okB&&dom<=1)}}
function cicStats(e){e=semHist(e);const c=cicOf(e);if(!c)return null;const L=c.p.length;let wk=0,mx=0;for(let i=0;i<L;i++){const k=c.p[i];if(k==='F')continue;const H=horDia(e,dn(ANC)+i-offOf(e));wk+=H.pm;mx=Math.max(mx,H.pm)}return{wk:wk/L*7/60,mx:mx/60}}
function rawP(e,n){return(S.pt[e.mat]?.[ds(n)]||[]).map(mins).filter(x=>x!=null).sort((a,b)=>a-b)}
function punches(e,n){let p=rawP(e,n);const nx=rawP(e,n+1),pv=rawP(e,n-1);
  if(pv.length%2===1&&p.length&&p[0]<360)p=p.slice(1);
  if(p.length%2===1&&nx.length&&nx[0]<360)p=[...p,nx[0]+1440];return p}
function work(p){let w=0,gap=0;for(let i=0;i+1<p.length;i+=2)w+=p[i+1]-p[i];for(let i=1;i+1<p.length;i+=2)gap=Math.max(gap,p[i+1]-p[i]);return{w,gap}}
/* the engine: planned schedule + punches -> actual and projected codes, with automatic compensatory rest */
function timeline(e,A,B){
  const D={},hasP={};
  for(let n=A;n<=B;n++){const b=base(e,n),aj=S.aj[e.mat]?.[ds(n)],pc=b==='DES'?'DES':aj&&aj.c?aj.c:b,P=PONTO?punches(e,n):[];D[n]={b,aj,pc,P,wk:P.length>0}}
  const any=Object.values(D).some(d=>d.wk);
  for(let n=A;n<=B;n++){const d=D[n];let c=d.pc;
    if(d.wk){c=REST.has(d.pc)?'AR':(d.pc==='FE'||d.pc==='TF')?'TF':'T';if(AUS.has(d.pc))d.conf=d.pc}
    else if((d.pc==='T'||d.pc==='TF')&&n<X.NH&&any)c='SB';
    d.c=c}
  const used=new Set();
  for(let n=A;n<=B;n++){const d=D[n];if(d.c!=='AR')continue;
    const prazo=e.regime==='EQ'?n+10:eom(n);d.prazo=prazo;
    let f=null;
    for(let k=Math.max(A,e.regime==='EQ'?n+1:dn(ds(n).slice(0,8)+'01'));k<=Math.min(B,prazo);k++){const x=D[k];if(x&&!used.has(k)&&x.aj&&x.aj.c==='FC'&&!x.wk){f=k;break}}
    if(f===null)for(let k=n+1;k<=Math.min(B,prazo);k++){const x=D[k];if(x&&!used.has(k)&&!x.wk&&(x.c==='T'||x.c==='SB')){f=k;x.c=!PONTO||k>=X.NH?'FO':'FC';x.auto=1;break}}
    if(f!==null){used.add(f);d.folga=f;D[f].de=n}}
  return D}
function evalEmp0(e,ym){
  const R=rng(ym),A=R.a-35,B=R.mb+15,D=timeline(e,A,B),em=noMes(e,ym),H=hor(em);
  /* plantão em ciclo próprio (4x2, 6S, 2x1): as folgas giram e não casam com a semana; isso não é violação, então as regras de semana fechada não se aplicam. No mês inteiro o mínimo é o mesmo de todos (9 em 30/31 dias, Cl. 10 §2 III); só no mês incompleto (vigência, férias) ele arredonda para baixo */
  const rot=/^PL/.test(em.ciclo||'')||turObrig(em),arr=rot?Math.floor:Math.ceil;
  const o={e,D,codes:{},trab:0,rep:0,aus:0,dom:0,seq:0,fo:0,min:(R.full?Math.ceil:arr)(2*(R.b-R.a+1)/7),al:[],bad:new Set(),hmes:0,hdesc:0,he50:0,he100:0,hfer:0,deb:0,bh:{},days:[],sev:''};
  const add=(sev,quando,txt,cl,dia)=>{o.al.push({sev,quando,txt,cl,dia});if(dia!=null&&sev==='v')o.bad.add(dia)};
  const C=n=>D[n]?D[n].c:base(e,n);
  for(let n=R.ma;n<=R.mb;n++)o.codes[n]=C(n);
  {let f=0;for(let n=R.a;n<=R.b;n++)if(C(n)==='FER'||C(n)==='DES')f++;if(f){o.fer=f;o.min=Math.max(0,arr(2*(R.b-R.a+1-f)/7))}}   // férias: o mínimo de repousos conta só os dias em que ele trabalha (período de retorno)
  const c12=!!cicOf(em)?.reg12;
  const cs=cicStats(em);if(cs){if(c12){if(cs.mx>12.001)add('v','cadastro','Jornada padrão de '+hm(cs.mx)+' por dia (12x36: 12h de trabalho)','Cl. 9ª')}else if(cs.mx>9.001)add(e.regime==='EQ'&&cs.mx<=10?'a':'v','cadastro','Jornada padrão de '+hm(cs.mx)+' por dia (máximo 9h normais'+(e.regime==='EQ'?'; no turno Equatorial até 8h24, variação até 10h aferida no mês':'')+')',e.regime==='EQ'?'Cl. 10 §2 I–II':'Cl. 3ª §1');if(cs.wk>42.01)add('v','cadastro','Jornada padrão média de '+hm(cs.wk)+' por semana (máximo 42h)','Cl. 3ª caput')}
  for(let n=R.a;n<=R.b;n++){const k=C(n);if(WORK.has(k))o.trab++;if(REST.has(k))o.rep++;if(AUS.has(k))o.aus++;if(wd(n)===6&&REST.has(k))o.dom++;if(k==='FO')o.fo++}
  {let br=0;for(let n=R.a;n<=R.b;n++)if(C(n)==='BR')br++;if(br)add('a','mês',br+' dia(s) em branco (sem escala lançada) no período: a conferência só vale depois de lançar a escala','Cl. 5ª IV');}
  let run=0;for(let n=A;n<=R.b;n++){run=WORK.has(C(n))?run+1:0;if(n>=R.a){o.seq=Math.max(o.seq,run);if(run===7)add('v',brs(n),'7º dia consecutivo de trabalho','Cl. 5ª III',n);else if(run>7)o.bad.add(n)}}
  let comp=false;for(let n=R.a;n<=R.b;n++){const k=C(n);if(k==='AR'||k==='FC'||k==='FO')comp=true}
  let worksSun=false;for(let n=A;n<=R.b;n++)if(wd(n)===6&&WORK.has(C(n)))worksSun=true;
  const N=e.sexo==='F'?2:4;
  for(let m=R.a-wd(R.a);m<=R.b;m+=7){const su=m+6;if(su<R.a||su>R.b)continue;
    let r=0,w=0,sa=0,fi=0;for(let k=m;k<=su;k++){const x=C(k);if(REST.has(x))r++;if(WORK.has(x))w++;if(x==='SA')sa++;if(x==='FI')fi++}
    const q='sem. '+brs(m)+'–'+brs(su);
    let au=0;for(let k=m;k<=su;k++)if(AUS.has(C(k)))au++;if(r<2&&w>0&&!au)comp=true;
    let lv=0;for(let k=m;k<=su;k++)if(C(k)==='FER'||C(k)==='AF'||C(k)==='DES')lv++;
    if(r===0&&w>0&&!lv)add('v',q,'Semana sem nenhum repouso','Cl. 5ª II',su);
    else if(r===1&&w>0&&!lv&&!rot)add('a',q,'Semana com 1 repouso: precisa de compensação no mês','Cl. 5ª II');
    if(sa>0&&r-sa<1)add('v',q,'Sobreaviso em todos os repousos da semana','Cl. 10 §2 VI',su);
    if(fi>0)add('i',q,'Falta injustificada: perde a remuneração do repouso da semana','Cl. 4ª §4');
    if(!rot&&worksSun&&WORK.has(C(su))){let ok=false;for(let j=0;j<N;j++)if(!WORK.has(C(su-7*j)))ok=true;
      if(!ok)add(e.sexo==='F'?'v':'a',q,'Sem domingo de repouso nas últimas '+N+' semanas'+(e.sexo==='F'?' (empregada: quinzenal, art. 386 CLT)':' (aditivo: preferencialmente 1 a cada 4 semanas)'),'Cl. 4ª §6',e.sexo==='F'?su:null)}}
  if(!R.full){const dias=R.b-R.a+1-(o.fer||0),mp=Math.max(0,arr(2*dias/7));o.minP=mp;
    if(o.rep<mp&&(e.regime==='EQ'||comp)){if(o.aus>0)add('a','mês','Repousos '+o.rep+' de '+mp+' (mínimo proporcional de '+brs(R.a)+' a '+brs(R.b)+'), com '+o.aus+' dia(s) de ausência ou sem batida: conferir','Cl. 16 §5; Cl. 5ª I');else add('v','mês','Só '+o.rep+' repousos de '+brs(R.a)+' a '+brs(R.b)+'; mínimo proporcional '+mp+' ('+dias+' dias × 2 ÷ 7)','Cl. 16 §5; Cl. 5ª I')}
    else if(o.rep<mp)add('a','mês','Só '+o.rep+' repousos de '+brs(R.a)+' a '+brs(R.b)+'; mínimo proporcional '+mp+' ('+dias+' dias × 2 ÷ 7), sem compensação registrada: confira a escala','Cl. 16 §5; Cl. 5ª I');
    else add('i','mês','Período parcial ('+brs(R.a)+' a '+brs(R.b)+'): o mínimo de repousos é proporcional ao período ('+mp+' em '+dias+' dias)','Cl. 16 §5; Cl. 5ª I')}
  else if(o.rep<o.min&&(e.regime==='EQ'||comp)){if(o.aus>0)add('a','mês','Repousos '+o.rep+' de '+o.min+' mínimos, com '+o.aus+' dia(s) de ausência ou sem batida: conferir','Cl. 5ª I');else add('v','mês','Só '+o.rep+' repousos no mês; mínimo '+o.min,(e.regime==='EQ'?'Cl. 10 §2 III':'Cl. 5ª I'))}
  if(R.full&&o.rep<o.min&&!(e.regime==='EQ'||comp))add('a','mês','Só '+o.rep+' repousos no mês; mínimo '+o.min+', sem compensação registrada: confira se a escala cumpre o mínimo','Cl. 5ª I');
  if(e.regime==='EQ'&&R.full){const d=R.mb-R.ma+1,mx=d<=29?20:d===30?21:22;const t=Object.values(o.codes).filter(k=>k==='T'||k==='TF').length;if(t>mx)add('v','mês',t+' dias de trabalho; máximo '+mx+' no regime Equatorial','Cl. 10 §2 II')}
  for(let n=R.a;n<=R.b;n++){const d=D[n],k=d.c,s=ds(n),em=!!(d.aj&&d.aj.em);
    if(d.aj&&d.aj.c&&d.aj.t&&d.aj.c!==d.b&&(WORK.has(d.aj.c)||WORK.has(d.b))&&!em&&!(ehTroca(d.aj)&&WORK.has(d.aj.c))){const lead=(n*1440+H.ent)-(Math.floor(d.aj.t/6e4)-now.getTimezoneOffset());if(lead<48*60)add('a',brs(n),'Escala alterada ('+d.b+'→'+d.aj.c+') com menos de 48h','Cl. 5ª IV')}
    if(d.conf)add('a',brs(n),'Batida em dia marcado como '+COD[d.conf]+': conferir','');
    if(k==='SB')add('a',brs(n),'Dia de trabalho sem batida: falta, abono ou esquecimento?','Cl. 4ª §2 e §4');
    if(k==='FO')add('a',brs(n),'Folga obrigatória em '+WDN[wd(n)].toLowerCase()+' '+brs(n)+' pelo trabalho no repouso de '+brs(d.de),'Cl. 6ª');
    if(!d.wk)continue;
    const Hd=horDia(e,n),P=d.P,{w,gap}=work(P),row={n,k,P,w,pm:Hd.pm,he:0,h100:0,tipo:k,al:[]};
    const ad=(sev,txt,cl)=>{row.al.push(txt);add(sev,brs(n),txt,cl,sev==='v'?n:null)};
    if(P.length%2)ad('a','Batidas incompletas ('+P.length+')','');
    if(e.regime==='EQ'&&w>360&&(P.length===2||gap<60)){o.hdesc++;row.al.push('Turno sem intervalo de 1h: Hora Descanso indenizatória')}
    else if(w>360&&P.length>=4&&gap<60)ad('v','Intervalo de '+gap+' min em jornada acima de 6h','Cl. 3ª §6 (art. 71 CLT)');
    else if(w>360&&P.length===2)ad('a','Jornada acima de 6h sem registro de intervalo','Cl. 3ª §6 (art. 71 CLT)');
    if(w>(c12?720+TOL:600))ad(em?'a':'v','Dia com '+hm(w/60)+' de trabalho (limite '+(c12?'12h no 12x36':'10h')+')'+(em?', emergência':''),c12?'Cl. 9ª':'Cl. 7ª §4');
    if(k==='T'||k==='TF')o.hmes+=w/60;
    if(k==='T'&&e.regime==='EQ'){row.he=(w-Hd.pm)/60}
    else if(k==='T'&&!c12){const df=w-Hd.pm;if(df>TOL){row.he=df/60;if(e.dest==='banco')o.bh[s]=df/60;else o.he50+=df/60}else if(df<-TOL){row.he=df/60;o.deb+=-df/60;if(e.dest==='banco')o.bh[s]=df/60}}
    if(k==='AR'){if(d.folga!=null){const x=Math.max(0,w-Hd.pm);row.he=x/60;o.he50+=x/60;row.f=d.folga}
      else{row.h100=w/60;o.he100+=w/60;ad('v','Trabalho no repouso sem dia de trabalho disponível para folga até '+brs(d.prazo)+': pagar '+hm(w/60)+' com 100%','Cl. 5ª §4')}
      if(!em&&e.regime!=='EQ')ad('a','Trabalho no repouso: confirme emergência (art. 61) ou convocação com 48h','Cl. 6ª')}
    if(k==='TF'){o.hfer+=w/60;ad('i','Trabalho em feriado: '+hm(w/60)+', tratar pela Cl. 33ª da CCT','Cl. 4ª §5')}
    const nd=D[n+1];if(nd){let ns=null;if(nd.wk)ns=nd.P[0]+1440;else if(nd.c==='T'||nd.c==='TF')ns=horDia(e,n+1).ent+1440;const last=P[P.length-1];if(ns!=null&&ns-last<660)ad(em?'a':'v','Interjornada de '+hm((ns-last)/60)+' até '+brs(n+1),'Cl. 4ª §7')}
    o.days.push(row)}
  if(e.regime==='EQ'){if(o.hdesc)add('i','mês',o.hdesc+' turno(s) acima de 6h sem intervalo de 1h: Hora Descanso indenizatória','Cl. 10 §2 IV');
    if(R.full){const d=R.mb-R.ma+1,lim=d<=29?168:d===30?176:184;if(o.hmes>lim){o.he50+=o.hmes-lim;add('i','mês',hm(o.hmes)+' trabalhadas no mês; '+hm(o.hmes-lim)+' acima de '+lim+'h são extras com 50%','Cl. 10 §2 II e IV')}}
    else if(o.hmes)add('i','mês','Mês parcial: horas extras do regime Equatorial só são apuradas sobre o limite do mês inteiro','Cl. 10 §2 IV')}
  if(c12){if(R.full){const d=R.mb-R.ma+1,lim=6*d;if(o.hmes>lim){o.he50+=o.hmes-lim;add('i','mês',hm(o.hmes)+' trabalhadas no mês; '+hm(o.hmes-lim)+' acima de '+lim+'h: compensar no banco de horas ou pagar com 50%','Cl. 9ª §2')}}else if(o.hmes)add('i','mês','Mês parcial: o excedente do 12x36 só é apurado sobre o limite do mês inteiro (42h × dias ÷ 7)','Cl. 9ª §2')}
  o.sev=o.al.some(x=>x.sev==='v')?'v':o.al.some(x=>x.sev==='a')?'a':'o';
  return o}
/* Cache da conferência por pessoa: só recalcula quem mudou (cadastro, ajustes, batidas) ou quando mudam o período, a data de referência, os feriados, os ciclos ou os tipos de equipe */
const EVC=new Map();let GSIG='';
function gsigNovo(){const tp={};for(const k of Object.keys(S.tp))if(!k.startsWith('cf|'))tp[k]=S.tp[k];GSIG=JSON.stringify([X.mes,X.PER,X.NH,S.fer,S.aus,S.cic,tp]);if(EVC.size>4000)EVC.clear()}
function evalEmp(e,ym){const sig=GSIG+'|'+JSON.stringify(e)+'|'+JSON.stringify(S.aj[e.mat]||0)+'|'+JSON.stringify(S.pt[e.mat]||0),h=EVC.get(e.mat+'|'+ym);
  if(h&&h.sig===sig){h.o.e=e;return h.o}
  const o=evalEmp0(e,ym);EVC.set(e.mat+'|'+ym,{sig,o});return o}
function rng(ym){const[y,m]=ym.split('-').map(Number);const a=Date.UTC(y,m-1,1)/864e5,b=Date.UTC(y,m,0)/864e5;const r={a:Math.max(a,dn(VIG)),b:Math.min(b,dn(FIM)),full:a>=dn(VIG)&&b<=dn(FIM),ma:a,mb:b};
  if(X.PER&&ym===X.mes){const pa=Math.max(dn(VIG),dn(X.PER.ini)),pb=Math.min(dn(FIM),dn(X.PER.fim));if(pb>=pa&&(pa!==r.a||pb!==r.b)){r.a=pa;r.b=pb;r.full=false;r.ma=pa;r.mb=pb}}
  else if(X.PERUI&&ym===X.mes){r.ma=Math.max(a,dn(X.PERUI.i));r.mb=Math.min(b,dn(X.PERUI.f))}   // datas digitadas = mês inteiro: regras do mês completo, mas o calendário mostra só o período
  return r}
function banco(e){
  const L=[];for(const l of Object.values(S.bh).flatMap(o=>Object.values(o||{})))if(l&&l.mat===e.mat)L.push({data:l.data,h:+l.h});
  L.sort((x,y)=>x.data<y.data?-1:1);const Q=[];let deb=0;
  for(const l of L){if(l.h>=0)Q.push({data:l.data,h:l.h,venc:addM(l.data,6)});else{let d=-l.h;while(d>0&&Q.length){const q=Q[0],u=Math.min(q.h,d);q.h-=u;d-=u;if(q.h<=1e-9)Q.shift()}deb+=d}}
  const ref=ds(X.NH),saldo=Q.reduce((s,q)=>s+q.h,0)-deb,venc=Q.filter(q=>q.venc<ref).reduce((s,q)=>s+q.h,0),prox=Q.find(q=>q.venc>=ref);
  return{saldo,venc,prox}}
const BASES=['Bacabal','Santa Inês','Itapecuru','Pedreiras','Presidente Dutra','SPOT Santa Inês','SPOT Barra do Corda'];
const HOJE=now.getFullYear()+'-'+p2(now.getMonth()+1)+'-'+p2(now.getDate());
const nrm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
const sid=s=>String(s).normalize('NFD').replace(/[^\w.-]/g,'').slice(0,60)||('x'+Date.now());
const TIPOS=[
 {id:'com',nome:'Comercial seg a sex (Ligação Nova Multi, Corte e Religação, Seemoney, Plantão moto)',sg:'COM',ciclo:'5x2-SD',n:1,off:[0],h:['07:00','12:00','14:00','17:24']},
 {id:'emg',nome:'Comercial com acionamento emergencial (Construção, linha viva, poda, TAT)',sg:'CON',ciclo:'5x2-SD',n:1,off:[0],h:['07:00','12:00','14:00','17:24']},
 {id:'p16',nome:'Plantão 16h: 6 pessoas, turnos 07–15 e 15–23, todos os dias',sg:'P16',ciclo:'PL16-4x2',n:6,off:[0,0,2,2,4,4],h:['07:00','11:00','11:00','15:00']},
 {id:'p8',nome:'Plantão 8h: 3 pessoas, 08–18 com almoço 12–14, todos os dias',sg:'P8',ciclo:'PL8-2x1',n:3,off:[0,1,2],h:['08:00','12:00','14:00','18:00']}];
/* ---------- Escala por tipo de equipe e alocação dos colaboradores do cadastro ---------- */
const OFFS={'PL16-4x2':[0,0,2,2,4,4],'PL8-4x2':[0,0,2,2,4,4],'PL8-2x1':[0,1,2]};
const PRES=()=>({com:TIPOS[0],emg:TIPOS[1],p16:TIPOS[2],p8:TIPOS[3]});
const PADRAO={'emerg 16h':['p16'],'emerg 8h':['p8'],'construcao':['emg'],'construcao leve':['emg'],'linha viva':['emg'],'poda':['emg'],'tat':['emg']};
const tkey=t=>nrm(t).replace(/ /g,'_')||'sem_tipo';
const ehFolg=eq=>/^folguista/i.test(eq||''),tipoDe=c=>c.tipo||'';
const JORD=new WeakMap(),jOrdM=v=>{let r=JORD.get(v);if(!r){r=jOrd(v);JORD.set(v,r)}return r},jOrd=v=>Array.isArray(v)?v.map(jOrd):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort((a,b)=>a.length-b.length||(a<b?-1:a>b?1:0)).map(k=>[k,jOrd(v[k])])):v;
function cfgTipo(t){const s=S.tp[tkey(t)];if(s&&s.ciclo)return{...jOrdM(s),regime:'CC'};const[p]=PADRAO[nrm(t)]||['com'],P=PRES()[p];return{ciclo:P.ciclo,regime:'CC',h1:P.h[0],h2:P.h[1],h3:P.h[2],h4:P.h[3],pad:true}}
const tituloBase=t=>String(t).toLowerCase().split(' ').map(w=>/^(do|da|de|dos|das)$/.test(w)||!w?w:w[0].toUpperCase()+w.slice(1)).join(' ');
const SIGLA_BASE={bcb:'bacabal',pdt:'presidente dutra','pres dutra':'presidente dutra',pds:'pedreiras',itm:'itapecuru',bdc:'barra do corda',sti:'santa ines'};
function baseDe(c){let n=nrm(c.base_nome);if(!n)return BASES[0];n=SIGLA_BASE[n]||n;const al={'spot sti':'SPOT Santa Inês','sti':'Santa Inês'},b=BASES.find(x=>nrm(x)===n)||(al[n]?BASES.find(x=>x===al[n]):null);if(b)return b;const nome=tituloBase(n);if(!BASES.includes(nome))BASES.push(nome);return nome}
const grupoDe=c=>(c.base||'')+'|'+(ehFolg(c.equipe)?'FOLGUISTA '+String(c.tipo||'').toUpperCase():String(c.equipe||'').toUpperCase().replace(/[MT]$/,''));
function tiposCad(){const s=new Set();for(const c of X.CAD.values()){if(c.ativo===false)continue;const t=tipoDe(c);if(t)s.add(t)}return[...s].sort((a,b)=>a.localeCompare(b,'pt'))}
/* Início da escala por equipe: a equipe começa o dia 1 do ciclo na data escolhida (padrão: a âncora, segunda 14/12/2026) */
const iniKey=c=>'ini|'+grupoDe(c),iniEq=c=>S.tp[iniKey(c)]?.ini||'';
function offIni(ciclo,ini){const L=(S.cic.find(x=>x.id===ciclo)||{p:[0]}).p.length;if(!ini)return 0;return(((-(dn(ini)-dn(ANC)))%L)+L)%L}
let GIDX=null,GCAD=null,GFORA='';
/* Posição de cada pessoa no ciclo da equipe (plantões escalonados e 12x36): fica gravada em tp/cfg 'of|chapa' na primeira vez.
   Quem já tem posição a mantém quando alguém entra ou sai; quem chega ocupa a menor posição livre. Sem nada gravado, a ordem é a de antes (equipe, chapa). */
const POSC=new Map(),POSQ={};let SIMULA=false;let posTm=null,posTp=null;
function posFila(k,v){S.tp[k]=v;if(SIMULA)return;POSQ[k]=v;clearTimeout(posTm);posTm=setTimeout(()=>{const o={...POSQ};for(const x in POSQ)delete POSQ[x];if(X.db)X.db.doc('tp/cfg').update({t:o}).catch(()=>{})},800)}
function posDe(c,key,L,campo){if(posTp!==S.tp||POSC.gidx!==GIDX){POSC.clear();posTp=S.tp;POSC.gidx=GIDX}
  const ck=key+'#'+campo;let m=POSC.get(ck);
  if(!m){m=new Map();const usados=new Set(),novos=[];
    for(const x of L){const v=S.tp['of|'+chp(x.chapa)],n=v&&v[campo];if(Number.isInteger(n)&&!usados.has(n)){m.set(x.chapa,n);usados.add(n)}else novos.push(x)}
    let n=0;for(const x of novos){while(usados.has(n))n++;m.set(x.chapa,n);usados.add(n);const k='of|'+chp(x.chapa);posFila(k,{...(S.tp[k]||{}),[campo]:n})}
    POSC.set(ck,m)}
  if(m.has(c.chapa))return m.get(c.chapa);const v=S.tp['of|'+chp(c.chapa)];return v&&Number.isInteger(v[campo])?v[campo]:0}
const foraChaves=()=>Object.keys(S.tp).filter(k=>k.startsWith('fora|')&&S.tp[k]).join(),ehFora=m=>!!S.tp['fora|'+chp(m)];
function gIdx(){const fk=foraChaves();if(GCAD!==X.CAD||GFORA!==fk){GCAD=X.CAD;GFORA=fk;GIDX=new Map();for(const x of X.CAD.values()){if(x.ativo===false||ehFora(x.chapa)||(x.saida&&x.saida<HOJE))continue;const k=tipoDe(x)+'|'+grupoDe(x);(GIDX.get(k)||GIDX.set(k,[]).get(k)).push(x)}
  for(const a of GIDX.values())a.sort((a,b)=>(a.equipe||'').localeCompare(b.equipe||'')||a.chapa.localeCompare(b.chapa))}return GIDX}
/* A escala acompanha o cadastro: só está nela quem tem equipe no Gerenciador. De quem foi editado à mão (man) ficam os dados de escala; o vínculo é sempre o do cadastro */
const DADOS_ESCALA=['ciclo','off','h1','h2','h3','h4','tA','tB','tu','dest'];
function comAjuste(n,e){if(e.man){for(const k of DADOS_ESCALA)if(e[k]!==undefined)n[k]=e[k];n.man=true}return n}
/* A escala de quem ainda não tem registro é montada aqui, a partir do cadastro. Sem gravar, as outras telas (Ponto Diário, Horas Extras) não a enxergam: grava uma vez, depois de carregar tudo */
/* Tudo da cópia gravada que as outras telas usam (jornada/escala_prevista.py): se um destes mudou no cadastro ou na configuração, a cópia é regravada */
const CAMPOS_COPIA=['equipe','base','saida','ciclo','off','h1','h2','h3','h4','hsx','hq','tu','tA','tB'],sigCopia=e=>JSON.stringify(CAMPOS_COPIA.map(k=>(v=>v===''||v===undefined?null:v)(e?.[k])));
function gravaFaltantes(){if(X.faltantesGravados||!X.db||!X.CAD||!X.EMPS_BD||!X.TP_OK||!X.CIC_OK||!X.AJ_OK)return;X.faltantesGravados=true;
  const L=S.emps.filter(e=>e.ciclo&&!e.ex&&!e.man&&(!X.EMPS_BD.has(chp(e.mat))||X.EMPS_BD.get(chp(e.mat))!==sigCopia(e)));if(!L.length)return;
  (async()=>{for(let i=0;i<L.length;i+=150)await X.gravaLote(L.slice(i,i+150),true)})()}
function syncCad(){if(!X.CAD)return;const seen=new Set(),L=[];
  for(const e of S.emps){const k=chp(e.mat),c=X.CAD.get(k),ok=!!(c&&c.ativo!==false&&tipoDe(c));seen.add(k);if(ehFora(e.mat))continue;
    if(e.ex)L.push(e);else if(ok)L.push(comAjuste(montaEmp(c,e),e))}  // saiu do cadastro ou ficou sem equipe: não aparece
  for(const c of X.CAD.values())if(c.ativo!==false&&tipoDe(c)&&!seen.has(chp(c.chapa))&&!ehFora(c.chapa))L.push(montaEmp(c));
  S.emps=L;gravaFaltantes()}
function montaEmp(c,old){const t=tipoDe(c),f=cfgTipo(t),offs=OFFS[f.ciclo]||[0],L0=(S.cic.find(x=>x.id===f.ciclo)||{p:[0]}).p.length,oi=offIni(f.ciclo,iniEq(c));
  const gkey=t+'|'+grupoDe(c),g=gIdx().get(gkey)||[],i=OFFS[f.ciclo]?posDe(c,gkey,g,'i'):0;
  const o={...(old||{}),saida:c.saida||null,mat:old?.mat||c.chapa,nome:c.nome,sexo:c.sexo||old?.sexo||'M',base:baseDe(c),equipe:String(c.equipe||'Sem equipe').toUpperCase(),tpe:t,funcao:c.funcao||'',setor:c.setor||'',ger:c.gerente||'',sup:c.supervisor||'',coord:c.coordenador||'',regime:'CC',ciclo:f.ciclo,off:(offs[i%offs.length]+oi)%L0,h1:f.h1,h2:f.h2,h3:f.h3,h4:f.h4,tA:f.tA||null,tB:f.tB||null,ex:false},r=S.tp['rg|'+chp(c.chapa)];
  const hk=S.tp['hq|'+chp(c.chapa)]||{};
  {const v=hk.q,id=v&&v!=='-'?v:v==='-'?tipoHq(t,f):(semAc(t)==='ADMINISTRATIVO'&&!f.hq?hqSug(c):tipoHq(t,f));const q=HQL().find(x=>x.id===id)||null;hqAplica(o,q);
    if(q&&q.k==='r'&&S.cic.some(x=>x.id==='12x36')){const fr=q.fun?new RegExp(q.fun.split(',').map(x=>x.trim()).filter(Boolean).join('|'),'i'):null,gv=fr?g.filter(x=>fr.test(nrm(x.funcao||'').toUpperCase())):g,j=posDe(c,gkey+'|'+q.fun,gv,'j');let v=0;for(const[d,a]of Object.entries(S.aj[o.mat]||{}))if(a&&!ehTroca(a)&&(a.c==='T'||a.c==='F'))v+=((dn(d)-dn(ANC))%2+2+(a.c==='T'?0:1))%2?-1:1;o.ciclo='12x36';o.off=v>0?0:v<0?1:j%2}}   // vigia 12x36: ciclo 12x36; o lado da alternância segue os dias já marcados na escala (ajustes) e, sem eles, alterna entre os vigias da equipe   // horário do quadro: da pessoa, sugerido pelo setor/função (administrativos) ou do tipo de equipe
  if(r&&r.c&&S.cic.some(x=>x.id===r.c)){o.ciclo=r.c;o.off=r.ini?offIni(r.c,r.ini):0;if(r.c!=='12x36'&&hqDe(o)?.k==='r'){hqAplica(o,null);o.tA=f.tA||null;o.tB=f.tB||null;o.h1=f.h1;o.h2=f.h2;o.h3=f.h3;o.h4=f.h4}   // regime próprio fora do 12x36: o horário 12x36 do quadro não vale; segue o tipo de equipe
    if(r.h1){o.h1=r.h1;o.h2=r.h2;o.h3=r.h3;o.h4=r.h4}}   // regime próprio da pessoa (ex.: 12x36), definido na Escala do mês
  if(hk.q==='*'&&Array.isArray(hk.h)&&hk.h.length===4){[o.h1,o.h2,o.h3,o.h4]=hk.h;o.hsx=hk.sx||null;   // horário só desta pessoa, digitado na caixa do nome
    if(cicOf(o)?.reg12){const q=HQL().find(x=>x.k==='r'&&x.tu);if(q){o.tA=[q.h[0],q.h[1]];o.tB=[q.h[2],q.h[3]]}}}
  return turFixa(o,(S.tp['tv|'+chp(c.chapa)]||{}).tu)}
/* ---------- Caixa do nome (JnPessoa.vue): dias de trabalho e horário de uma pessoa ----------
   dias: '' = padrão da equipe, '@id' = horário do quadro que já traz o 12x36 (vigia), ou o id do ciclo
   hq: '' = automático, '-' = do tipo de equipe, '*' = outro horário (h e sx), ou o id do quadro; tu: turno do 12x36 */
const CHAVES_PES=['hq','rg','tv'];
function pesEstado(e){const[q,r,t]=CHAVES_PES.map(x=>S.tp[x+'|'+chp(e.mat)]||{}),vg=HQL().some(x=>x.id===q.q&&x.k==='r'),pr=q.q==='*'&&Array.isArray(q.h),an=!!(r.c&&r.h1);
  return{dias:r.c||(vg?'@'+q.q:''),ini:r.c&&r.ini||'',hq:pr||an?'*':vg?'':q.q||'',h:pr?q.h.slice():an?[r.h1,r.h2,r.h3,r.h4]:['','','',''],sx:pr?q.sx||'':an&&e.hsx||'',tu:t.tu||''}}
const semanal=c=>{const p=c&&c.p||'';return p.length>0&&p.length%7===0&&p===p.slice(0,7).repeat(p.length/7)};
/* O que perguntar sobre o começo do ciclo: 'folga' (toda semana igual: em que dias folga), 'semana' (rodízio de domingos) ou 'dia' (12x36, plantões) */
function pesInicio(id){const c=S.cic.find(x=>x.id===id);return!c?'':semanal(c)?'folga':c.p.length%7?'dia':'semana'}
const segunda=s=>s?ds(dn(s)-wd(dn(s))):'';
function pesChaves(s){const vg=s.dias[0]==='@',m=pesInicio(s.dias),r12=vg||S.cic.find(x=>x.id===s.dias)?.reg12;
  return{hq:vg?{q:s.dias.slice(1),h:null,sx:null}:s.hq==='*'?(r12&&s.tu?null:{q:'*',h:s.h.slice(),sx:s.sx||null}):s.hq?{q:s.hq,h:null,sx:null}:null,
    rg:s.dias&&!vg?{c:s.dias,ini:m==='semana'?segunda(s.ini):s.ini,h1:null,h2:null,h3:null,h4:null}:null,tv:s.tu?{tu:s.tu}:null}}
/* Como a pessoa ficaria com essas escolhas, sem gravar nada */
function pesSimula(e,s){const c=X.CAD&&X.CAD.get(chp(e.mat));if(!c)return e;const tp=S.tp,ch=pesChaves(s),k=chp(e.mat);
  S.tp={...tp};for(const x of CHAVES_PES)if(ch[x])S.tp[x+'|'+k]=ch[x];else delete S.tp[x+'|'+k];
  SIMULA=true;try{return montaEmp(c,semHist({...e}))}finally{SIMULA=false;S.tp=tp}}
/* Mudança com data: vale a partir de qualquer dia da escala (VIG a FIM); a caixa sugere o dia 1º do mês seguinte */
const pesDesde=()=>addM(HOJE.slice(0,7)+'-01',1);
/* 'antes' é a pessoa como estava e 'n' como fica: guarda em n.hist o que valia até a véspera de 'desde' (null = sem mudança) e passa os dias
   em branco ('dias') para a escala nova. Versão igual à seguinte não fica guardada */
function pesHist(antes,n,desde,dias){let H=(antes.hist||[]).map(v=>({...v,exc:v.exc||[]}));
  // o que valia até a véspera continua valendo, inclusive nos dias em branco já preenchidos antes ('exc'), que seguem a versão seguinte
  if(desde){const A=ds(dn(desde)-1),L=H.filter(v=>v.ate>=A).concat({ate:A,st:pesFoto(antes),exc:[]});H=H.filter(v=>v.ate<A);
    for(const v of L){const exc=v.exc.filter(d=>d<=A);H.push({...v,ate:A,exc});if(!exc.length)break}}
  if(dias&&dias.length)H=H.map(v=>({...v,exc:[...new Set([...v.exc,...dias.filter(d=>d<=v.ate)])].sort()}));
  const f=x=>JSON.stringify(CAMPOS_HIST.map(k=>x[k]??null));while(H.length&&f(H[H.length-1].st)===f(n))H.pop();
  const o={...n};if(H.length)o.hist=H;else delete o.hist;return o}
const pesBrancos=e=>Object.entries(S.aj[e.mat]||{}).filter(([d,a])=>a&&a.c==='BR'&&d>=VIG).map(([d])=>d).sort();
const cicNome=c=>c?String(c.nome||c.id).replace(/\s*\((horário do cadastro|Cl\.[^)]*|\d\d–\d\d)\)/g,''):'';
const lista=a=>a.length>1?a.slice(0,-1).join(', ')+' e '+a[a.length-1]:a[0]||'';
/* Dias de trabalho em palavras. No ciclo semanal a folga depende do início (equipe que começa na quarta folga seg e ter), então sai da posição da pessoa, não do nome do ciclo */
function pesDias(e){e=semHist(e);const c=cicOf(e);if(c&&c.reg12)return'12x36, um dia sim, outro não';if(!semanal(c))return cicNome(c);const a=dn(ANC),F=[0,1,2,3,4,5,6].map(i=>slot(e,a+i)==='F'),d=WDN.map(x=>x.toLowerCase());
  const i=F.findIndex((f,j)=>!f&&F[(j+6)%7]),n=F.filter(f=>!f).length,seg=i>=0&&F.every((_,j)=>F[(i+j)%7]===(j>=n)),fo=seg?[...Array(7-n).keys()].map(j=>d[(i+n+j)%7]):d.filter((_,j)=>F[j]);
  if(!fo.length)return'Todos os dias, sem folga';const t=seg&&n>2?d[i]+' a '+d[(i+n-1)%7]:lista(d.filter((_,j)=>!F[j]));return t[0].toUpperCase()+t.slice(1)+', folga '+lista(fo)}
const temTurnos=e=>/[AB]/.test(cicOf(e)?.p||'');
function pesHoras(e){const f=(a,b)=>a+' às '+b,tu=turFixo(e);if(tu)return f(...e['t'+tu])+(tu==='A'?' (dia)':' (noite)');
  if(temTurnos(e)){const h=turHs(e);return['A','B'].filter(k=>h[k]).map(k=>(k==='A'?'manhã ':'tarde ')+f(h[k][0],h[k][1])).join(', ')}
  return f(e.h1,e.h4)+(e.h2&&e.h3&&e.h2!==e.h3?', almoço '+f(e.h2,e.h3):'')+(e.hsx&&e.hsx!==e.h4?', sexta até '+e.hsx:'')}
const grupoEmp=e=>{const c=X.CAD&&X.CAD.get(chp(e.mat));return c?grupoDe(c):''};
const FMAP={fBase:'base',fSetor:'setor',fGer:'ger',fCoord:'coord',fSup:'sup',fFunc:'func',fTipo:'tipo',fEq:'eq'};
const FV=id=>X.f[FMAP[id]]||[];
const fOk=(id,v)=>{const a=FV(id);return!a.length||a.includes(v)};
let SOB=new Map();   /* sobreaviso previsto: chapa → Set de datas */
const setorOf=e=>e.setor||(X.CAD&&X.CAD.get(chp(e.mat))?.setor)||'';
const ehAdm=e=>String(e.tpe||'').toUpperCase()==='ADMINISTRATIVO';
const respOf=e=>ehAdm(e)?e.equipe:e.coord;
/* Quem aparece na grade: o filtro "só com alertas" também esconde pessoas, e a mudança de grupo só pode atingir quem aparece. */
const naTela=EV=>X.f.soAl?EV.filter(o=>o.sev!=='o'):EV;
function filtered(){const t=String(X.f.busca||'').trim().toLowerCase(),cf=X.f.conf;
  const R0=ds(rng(X.mes).ma);return S.emps.filter(e=>!(e.saida&&e.saida<R0)&&fOk('fBase',e.base)&&(!cf||(cf==='c')===(cfEstado(gk(e)).s==='c'))&&(!FV('fEq').length||(!ehAdm(e)&&FV('fEq').includes(e.equipe)))&&fOk('fTipo',e.tpe)&&fOk('fGer',e.ger)&&fOk('fCoord',respOf(e))&&fOk('fSetor',setorOf(e))&&fOk('fSup',e.sup)&&fOk('fFunc',e.funcao||'')&&(!t||(e.nome+' '+e.mat).toLowerCase().includes(t))).sort((x,y)=>(x.base+'|'+String(x.tpe||'')+'|'+(ehFolg(x.equipe)?1:0)+'|'+eqJunta(x)+'|'+x.equipe).localeCompare(y.base+'|'+String(y.tpe||'')+'|'+(ehFolg(y.equipe)?1:0)+'|'+eqJunta(y)+'|'+y.equipe,'pt')||String(x.funcao||'').localeCompare(String(y.funcao||''),'pt')||x.nome.localeCompare(y.nome,'pt'))}
let CFS=null;
const cfKey=k=>'cf|'+X.mes+(X.PER?'@'+X.PER.ini+'..'+X.PER.fim:'')+'|'+k;
/* Troca de folga marcada na tela Marcação de folga (ponto/marcacao_folga.py): na assinatura vale o ajuste que havia antes dela,
   para a equipe continuar confirmada. Mudou o dia à mão depois ('t' novo), volta a contar como qualquer alteração. */
const ehTroca=a=>!!(a&&a.tf&&a.tf===a.t),ajSig=(d,a)=>{const x=ehTroca(a)?a.ant:a;return x&&(x.c||x.em||!x.st)?[d+x.c+(x.tu||'')+(x.hq||'')]:[]};
/* Assinatura da escala da equipe no mês (mesma conta de antes). ch = chapas que estavam na equipe quando ela foi confirmada:
   nos meses já encerrados, quem entrou depois não "desconfirma" a escala. */
function cfGrupos(){if(!CFS){CFS=new Map();for(const e of S.emps){const g=gk(e);(CFS.get(g)||CFS.set(g,{L:[],s:new Map()}).get(g)).L.push(e)}}return CFS}
const cfMembros=k=>{const G=cfGrupos().get(k);return G?[...new Set(G.L.map(e=>chp(e.mat)))].sort():[]};
const sigPes=e=>[e.mat,e.off,e.ciclo+(e.tu?'@'+e.tu:''),e.h1,e.h2,e.h3,e.h4];
/* no mês em que a escala da pessoa muda, cada trecho entra na assinatura; mudança em outro mês não desconfirma este */
function sigEsc(e,a,b){if(!(e.hist&&e.hist.length))return sigPes(e);let u=noDia(e,a);const r=sigPes(u);for(let n=a+1;n<=b;n++){const o=noDia(e,n);if(o!==u){u=o;r.push(ds(n)+':'+sigPes(o).slice(1).join())}}return r}
function cfSig(k,ch){const G=cfGrupos().get(k);if(!G)return'';const ck=ch?ch.join(','):'';if(G.s.has(ck))return G.s.get(ck);
  const RC=rng(X.mes),d1=ds(RC.ma),d2=ds(RC.mb),cs=ch&&new Set(ch),L=G.L.filter(e=>!cs||cs.has(chp(e.mat))).sort((a,b)=>a.mat<b.mat?-1:a.mat>b.mat?1:0);let r='';
  if(L.length){let t='';for(const e of L){const aj=S.aj[e.mat]||{};const au=(S.aus[chp(e.mat)]||[]).filter(a=>a.inicio<=d2&&a.fim>=d1);t+=(au.length?JSON.stringify(au)+'~':'')+[...sigEsc(e,RC.ma,RC.mb),Object.keys(aj).filter(d=>d>=d1&&d<=d2&&aj[d]).sort().flatMap(d=>ajSig(d,aj[d])).join(',')].join('~')+'|'}
    const gi=grupoEmp(L[0]);t+=JSON.stringify(cfgTipo(L[0].tpe))+(S.tp['ini|'+gi]?.ini||'');let h=5381;for(let i=0;i<t.length;i++)h=((h<<5)+h+t.charCodeAt(i))|0;r=(h>>>0).toString(36)+L.length}
  G.s.set(ck,r);return r}
/* Foto da escala no momento da confirmação: o código de cada dia do mês, por pessoa. Serve para listar, na reconfirmação,
   o que mudou desde a confirmação anterior. */
function cfSnap(k){const G=cfGrupos().get(k),R=rng(X.mes),d={};if(!G)return{a:R.ma,d};
  for(const e of G.L){const c=chp(e.mat);if(d[c])continue;const o=evalEmp(e,X.mes),a=[];for(let n=R.ma;n<=R.mb;n++)a.push(o.codes[n]||'');d[c]=a.join(',')}return{a:R.ma,d}}
const cfNovo=k=>({em:HOJE,sig:cfSig(k),ch:cfMembros(k),snap:cfSnap(k)});
const nomeDe=c=>{const e=S.emps.find(x=>chp(x.mat)===c);return e?e.nome:c};
/* O que mudou desde a confirmação anterior: [chapa, data, de, para] por dia; null quando a confirmação antiga não guardou a foto */
function cfDiff(k,snap,des){if(!snap||!snap.d)return null;const cur=cfSnap(k),out=[];
  for(const c of new Set([...Object.keys(snap.d),...Object.keys(cur.d)])){const o=snap.d[c],n=cur.d[c];
    if(o==null){out.push([c,'','','entrou na equipe']);continue}if(n==null){out.push([c,'','','saiu da equipe']);continue}
    const A=o.split(','),B=n.split(',');for(let i=0;i<B.length;i++)if((A[i]||'')!==B[i])out.push([c,ds(cur.a+i),A[i]||'—',B[i]||'—'])}
  if(!out.length)out.push(['','','',des?'confirmação desfeita e refeita, sem alteração nos dias':'horário, ciclo ou início da equipe alterado']);return out}
let EU_NOME=null;
function cfEstado(k){const key=cfKey(k),r=S.tp[key];if(!r)return{s:'p'};const enc=rng(X.mes).mb<X.NH,ch=enc&&Array.isArray(r.ch)?r.ch:null,ok=r.sig===cfSig(k,ch);
  if(ok&&!Array.isArray(r.ch))posFila(key,{...r,ch:cfMembros(k)});   // confirmação antiga: guarda quem estava na equipe
  return ok?{s:'c',em:r.em}:{s:'x',em:r.em}}
const ehT16=e=>/16\s*h/i.test(e.tpe||'');   /* só o plantão 16h tem dois turnos (M e T): vira um grupo só, ex.: MA-BCB-E001M/T */
const eqJunta=e=>String(e.equipe||'').replace(/(\d)[MT]$/,'$1'),gk=e=>e.base+' · '+(ehFolg(e.equipe)?'FOLGUISTA '+String(e.tpe||'').toUpperCase():ehT16(e)?eqJunta(e)+'M/T':e.equipe);
const nomeCurto=n=>{const p=String(n||'').trim().split(/\s+/);if(p.length<=2)return p.join(' ');let t=2;if(/^(de|da|do|das|dos|e)$/i.test(p[1]))t=3;return p.slice(0,t).join(' ')};
function feriasRuns(){const dias={},out=[],poe=(mat,d)=>(dias[mat]||(dias[mat]=new Set())).add(d);
  for(const[mat,L]of Object.entries(S.aus))for(const a of L)if(a.tipo==='FER')for(let n=dn(a.inicio);n<=dn(a.fim);n++)poe(mat,ds(n));
  for(const[mat,m]of Object.entries(S.aj))for(const k of Object.keys(m))if(m[k]&&m[k].c==='FER')poe(chp(mat),k);
  for(const[mat,set]of Object.entries(dias)){let r=null;for(const k of[...set].sort()){if(r&&dn(k)===dn(r.fim)+1)r.fim=k;else{r={mat,ini:k,fim:k};out.push(r)}}}return out}
function tamEsp(t){const f=cfgTipo(t);if(f.n!=null&&f.n!=='')return+f.n||0;const o=OFFS[f.ciclo];return o&&o.length>1?o.length:0}
function incompletas(){const out=[];if(!X.CAD)return out;
  for(const[k,a]of gIdx()){const i=k.indexOf('|'),t=k.slice(0,i),g=k.slice(i+1);if(!t||t.toUpperCase()==='ADMINISTRATIVO'||/^FOLGUISTA/i.test(g.split('|').slice(1).join('|')))continue;
    const n=tamEsp(t);if(n>1&&a.length<n)out.push({t,g,tem:a.length,n,a})}
  return out.sort((x,y)=>x.t.localeCompare(y.t,'pt')||x.g.localeCompare(y.g,'pt'))}
const vazio=g=>g.split('|').join(' · ');
const FUNC_COORD=/coordenador|supervisor|gerente|diretor|presidente/i;
const fgIs=(mat,n)=>S.aj[mat]?.[ds(n)]?.c==='F';
function fgStat(mat,R){let rep=0;for(let n=R.a;n<=R.b;n++)if(fgIs(mat,n))rep++;const min=Math.ceil(2*(R.b-R.a+1)/7),sem=[];
  for(let m=R.a-wd(R.a);m+6<=R.b;m+=7){if(m<R.a)continue;let r=0;for(let k=m;k<=m+6;k++)if(fgIs(mat,k))r++;if(r<2)sem.push(brs(m))}
  return{rep,min,sem,ok:rep>=min&&!sem.length}}
function sobBuild(){const m=new Map();for(const k of Object.keys(S.tp)){if(!k.startsWith('sob|')||!S.tp[k])continue;const p=k.split('|');if(p.length!==3)continue;(m.get(p[1])||m.set(p[1],new Set()).get(p[1])).add(p[2])}return m}
const sobHas=(mat,s)=>{const x=SOB.get(chp(mat));return!!x&&x.has(s)};
function sbFaixas(set){const L=[...set].sort(),F=[];for(const d of L){const f=F[F.length-1];if(f&&dn(d)===dn(f.fim)+1)f.fim=d;else F.push({ini:d,fim:d})}return F}
const TOLC=10;
function previsto(e,n){const a=S.aj[e.mat]?.[ds(n)];return a&&a.c?a.c:base(e,n)}
function cpDia(e,n,P){const ex=previsto(e,n),R=[];
  if(['FER','AF','FJ','FI'].includes(ex)){if(P.length)R.push({s:'a',t:'Batida em dia de '+(COD[ex]||ex).toLowerCase()});return R}
  if(ex==='T'||ex==='TF'||ex==='A'||ex==='B'){
    if(!P.length){R.push({s:'v',t:'Falta ou sem batida em dia de trabalho',k:'falta'});return R}
    const H=horDia(e,n),{w}=work(P),ent=P[0],sai=P[P.length-1];
    if(P.length%2)R.push({s:'a',t:'Batidas incompletas ('+P.length+')',k:'inc'});
    if(ent-H.ent>TOLC)R.push({s:'a',t:'Atraso de '+(ent-H.ent)+' min na entrada ('+tt(ent)+' em vez de '+tt(H.ent)+')',k:'atraso'});
    if(P.length%2===0&&H.sai-sai>TOLC)R.push({s:'a',t:'Saída '+(H.sai-sai)+' min antes do previsto ('+tt(sai)+' em vez de '+tt(H.sai)+')',k:'atraso'});
    if(P.length%2===0){const d=w-H.pm;if(d>TOLC)R.push({s:'a',t:'Horas a mais: '+hm(d/60),k:'mais',h:d/60});else if(d<-TOLC)R.push({s:'a',t:'Horas a menos: '+hm(-d/60),k:'menos',h:-d/60})}
    return R}
  if(P.length){const {w}=work(P);R.push({s:'v',t:(ex==='FE'?'Trabalhou em feriado':'Trabalhou na folga prevista')+(P.length%2?'':' ('+hm(w/60)+')'),k:'folga',h:w/60})}
  return R}
const REGRAS=[
 [/^Semana sem nenhum repouso/,'Ao menos 1 repouso em cada semana (segunda a domingo).','Marque um repouso (F) ou folga compensatória (FC) em algum dia dessa semana, clicando no dia da pessoa. Se a semana é de férias ou afastamento, lance FER ou AF.'],
 [/^Semana com 1 repouso/,'Ao menos 1 repouso por semana; a semana com só 1 repouso precisa de compensação no mês.','Confira se o mês tem os repousos mínimos (9 em meses de 30/31 dias, 8 em fevereiro). Para compensar, marque uma folga (FC) em outra semana. Em mês parcial (dez/2026 e jan/2028) a conferência mensal não é feita, por isso fica como atenção.'],
 [/^7º dia consecutivo/,'No máximo 6 dias consecutivos de trabalho, inclusive entre meses.','Coloque um repouso (F ou FC) antes do 7º dia seguido, clicando no dia da pessoa.'],
 [/^Só \d+ repousos de /,'Mês parcial (dezembro de 2026 a partir do dia 16): os limites e as médias mensais são medidos proporcionalmente ao período (Cl. 16 §5). Mínimo de repousos = 2 × dias do período ÷ 7, arredondado para cima. Vale quando há compensação de repouso entre semanas (Cl. 5ª I).','Marque folgas (FC) dentro do período até atingir o mínimo proporcional, ou volte o dia de trabalho extra para repouso. O dia trabalhado no repouso (ex.: sábado) só é compensado com folga de dia inteiro no mesmo mês.'],
 [/^Só \d+ repousos no mês/,'Mínimo de repousos no mês: 9 em meses de 30/31 dias e 8 em fevereiro (2 × dias ÷ 7, arredondado para cima).','Marque folgas (FC) até completar o mínimo do mês. Feriado não conta como repouso.'],
 [/dias de trabalho;/,'Limite de dias de trabalho no mês do regime Equatorial: 21 (30 dias), 22 (31 dias) e 20 (fevereiro).','Troque dias de trabalho por folga (FC) até ficar dentro do limite.'],
 [/^Repousos \d+ de \d+ mínimos/,'Mínimo de repousos no mês, com dias de ausência ou sem batida no período.','Confira os dias sem batida e as ausências; lance o código correto (falta, afastamento, férias) ou a folga que falta.'],
 [/^Sobreaviso em todos os repousos/,'Sobreaviso (Equatorial) só em um dos repousos da semana.','Deixe ao menos um repouso da semana sem sobreaviso (troque SA por F).'],
 [/^Interjornada/,'Interjornada de 11h entre a última batida de um dia e a primeira do seguinte.','Ajuste o horário do dia seguinte ou a escala para garantir 11h de descanso entre as jornadas.'],
 [/^Sem domingo de repouso/,'Quem trabalha aos domingos precisa de repouso dominical ao menos 1 vez a cada 4 semanas (a cada 2 para empregadas).','Marque um domingo de repouso (F) dentro do período indicado.'],
 [/^Dia de trabalho sem batida/,'Dia de trabalho sem batida é sinalizado: falta, abono ou esquecimento. Falta injustificada tira a remuneração do repouso da semana.','Lance a batida, ou mude o dia para falta justificada (FJ), falta injustificada (FI), afastamento (AF) ou férias (FER).'],
 [/^Falta injustificada/,'Falta injustificada tira a remuneração do repouso da semana.','Registro para a folha; confirme se a falta é injustificada ou lance FJ se houver justificativa.'],
 [/^Escala alterada/,'Mudança de escala lançada com menos de 48h, sem emergência, é sinalizada.','Se foi emergência, marque "emergência" no dia; senão, avise com 48h de antecedência.'],
 [/^Folga obrigatória em/,'Trabalho em repouso gera folga obrigatória no primeiro dia de trabalho seguinte sem batida, dentro do mesmo mês-calendário (Cl. 6ª).','O painel já agendou a folga (FO). Para escolher outra data, marque FC no dia desejado.'],
 [/^Trabalho no repouso sem dia de trabalho/,'Sem dia disponível no prazo para a folga obrigatória, as horas vão para 100%.','Abra um dia de folga dentro do prazo (marque FC) ou pague as horas com 100%.'],
 [/^Trabalho em feriado/,'Feriado trabalhado (TF): tratar pela Cl. 33ª da CCT. Só plantão 16h e plantão 8h têm escala no feriado.','Se a pessoa não deveria trabalhar no feriado, mude o dia para FE.'],
 [/^Mês parcial/,'No mês parcial o mínimo de repousos é proporcional ao período (Cl. 16 §5).','Nada a corrigir: é só um registro.'],
 [/^Batida em dia marcado/,'Batida em dia marcado como repouso ou ausência.','Confirme se a pessoa trabalhou; se sim, o dia vira trabalho em repouso (AR) com folga obrigatória.'],
 [/turno\(s\) acima de 6h sem intervalo/,'Intervalo mínimo de 1h em jornada acima de 6h (art. 71 da CLT); no regime Equatorial, gera a Hora Descanso indenizatória.','Registro para a folha.']
];
const empC=ch=>S.emps.find(e=>chp(e.mat)===chp(ch));
const colVal=(x,k)=>k==='fer'?(x.fer?x.fer.ini:'~'):k==='eq'?(x.eq||x.resp):(x[k]||'');
function colRows(){if(!X.CAD)return[];const fer=new Map();
  for(const r of feriasRuns()){const k=chp(r.mat),a=fer.get(k);const cur=dn(r.ini)<=X.NH&&X.NH<=dn(r.fim),fut=dn(r.fim)>=X.NH;
    if(!a||(cur&&!a.cur)||(!a.cur&&fut&&(!a.fut||r.ini<a.ini)))fer.set(k,{ini:r.ini,fim:r.fim,cur,fut})}
  const L=[];
  for(const c of X.CAD.values()){const adm=c.grupo==='Indireto',f=fer.get(chp(c.chapa));
    L.push({chapa:c.chapa,nome:c.nome||'',funcao:c.funcao||'',base:c.base?baseDe(c):'',setor:c.setor||'',ger:c.gerente||'',coord:c.coordenador||(adm?c.supervisor||'':''),sup:adm?'':(c.supervisor||''),resp:adm?(c.supervisor||''):'',tipo:tipoDe(c),eq:adm?'':String(c.equipe||''),
      sit:c.ativo===false?'Inativo':c.saida?'Desligado em '+br(ds(dn(c.saida)+1)):ehFora(c.chapa)?'Definir folga':'Na escala',fer:f&&f.fut?f:null})}
  for(const x of X.SEMV){if(X.CAD.has(chp(x.chapa)))continue;L.push({chapa:x.chapa,nome:x.nome||'',funcao:x.funcao||'',base:x.base?baseDe({base_nome:x.base}):'',setor:x.setor||'',ger:'',coord:'',sup:'',resp:'',tipo:'',eq:'',sit:x.grupo==='Não alocado'?'Não alocado':'Sem vínculo',fer:null})}
  return L}
const dMin=(x,y)=>{let m=mins(y)-mins(x);if(m<=0)m+=1440;return m};
const hDia=h=>dMin(h[0],h[1])+dMin(h[2],h[3]);
const hPer=h=>h[0]+'–'+h[1]+'<br>'+h[2]+'–'+h[3]+'<small>'+hm(hDia(h)/60)+'/dia</small>';
const hTur=t=>t.map((a,i)=>(i+1)+'º '+a[0]+'–'+a[1]).join('<br>')+'<small>'+hm(dMin(...t[0])/60)+'/turno</small>';
const hqDias=q=>({s:'Seg a sex',c:'Conforme o ciclo',r:'12x36'})[q.k]||'';
function horPdf(e){e=noMes(e);const q=hqDe(e),cy=S.cic.find(x=>x.id===e.ciclo)||{},A=e.tA||cy.tA,B=e.tB||cy.tB;
  const tf=turFixo(e);if(tf)return'12x36<br>'+(tf==='A'?'Dia ':'Noite ')+e['t'+tf][0]+'–'+e['t'+tf][1]+'<small>'+hm(dMin(...e['t'+tf])/60)+'/dia</small>';
  if(q&&q.tu)return(q.k==='r'?'12x36<br>':'')+hTur([[q.h[0],q.h[1]],[q.h[2],q.h[3]]]);
  if(q)return q.h[0]+'–'+q.h[1]+'<br>'+q.h[2]+'–'+q.h[3]+'<small>'+(q.k==='s'&&q.sx?'sex até '+q.sx:hm(hDia(q.h)/60)+'/dia')+'</small>';
  if(A||B)return hTur([A,B].filter(Boolean));
  return hPer([e.h1||'07:00',e.h2||'12:00',e.h3||'14:00',e.h4||'17:24'])}
const horTxt=e=>horPdf(e).replace(/<br>/g,' / ').replace(/<small>/g,' · ').replace(/<[^>]+>/g,'');
const hqCarga=q=>q.tu?hm(dMin(q.h[0],q.h[1])/60)+' por turno':q.k==='s'&&q.sx?hm(hDia(q.h)/60)+' seg a qui · '+hm(hDia([q.h[0],q.h[1],q.h[2],q.sx])/60)+' sex · '+hm((4*hDia(q.h)+hDia([q.h[0],q.h[1],q.h[2],q.sx]))/60)+'/semana':hm(hDia(q.h)/60)+'/dia'+(q.k==='s'?' · '+hm(5*hDia(q.h)/60)+'/semana':'');
/* feriado do dia: no cabeçalho, de qualquer base do filtro; com 'base', só o que vale para ela */
function dhFer(n,base){const s=ds(n),b=base===undefined?FV('fBase'):[base];return S.fer.find(f=>f.data===s&&(f.base==='Todas'||!b.length||b.includes(f.base)))}
const dhCls=(n,base)=>dhFer(n,base)?'fer':wd(n)===6?'dom':wd(n)===5?'sab':'';
const dhTit=(n,base)=>{const f=dhFer(n,base);return f?'Feriado'+(f.base==='Todas'?'':' só de '+f.base)+(f.desc?': '+f.desc:''):wd(n)===6?'Domingo':wd(n)===5?'Sábado':''};
const dhLbl=n=>+ds(n).slice(8)+'/'+ds(n).slice(5,7);
const chp=m=>String(m||'').replace(/\D/g,'').replace(/^0+/,'');
const setSOB=v=>{SOB=v},resetCFS=()=>{CFS=null}
return { VIG, FIM, ANC, TOL, COD, WORK, REST, AUS, DEFC, p2, dn, ds, wd, br, brs, mins, tt, hm, fx, eom, addM, ymAdd, WDN, MN, MESES, cicOf, empOf, isFer, HQ0, HQV, hqNome, semAc, HQL, lstAc, hqSug, tipoHq, hqAplica, hqDe, hor, offOf, turDia, turFixo, turFixa, turObrig, turAsk, horAsk, turCic, turHs, turBtns, temST, codVis, perguntaT, tiraST, ajVal, ajEnvia, slot, ausDe, base, turnoH, ehTroca, hqDia, horDia, cicCheck, cicStats, rawP, punches, work, timeline, evalEmp0, evalEmp, naTela, gsigNovo, rng, banco, chp, ehFolg, BASES, HOJE, nrm, sid, TIPOS, OFFS, PRES, PADRAO, tkey, tipoDe, cfgTipo, baseDe, grupoDe, tiposCad, iniKey, iniEq, offIni, posDe, ehFora, gIdx, comAjuste, sigCopia, gravaFaltantes, syncCad, montaEmp, CHAVES_PES, noDia, noMes, semHist, pesDesde, pesHist, pesBrancos, pesEstado, pesInicio, segunda, pesChaves, pesSimula, cicNome, semanal, pesDias, temTurnos, pesHoras, grupoEmp, DADOS_ESCALA, FV, fOk, setorOf, ehAdm, respOf, filtered, sobBuild, sobHas, cfKey, cfGrupos, cfMembros, cfSig, cfSnap, cfNovo, cfDiff, cfEstado, nomeDe, ehT16, eqJunta, gk, nomeCurto, feriasRuns, tamEsp, incompletas, vazio, FUNC_COORD, fgIs, fgStat, sbFaixas, previsto, cpDia, REGRAS, colRows, colVal, dMin, hDia, hqCarga, hPer, hTur, hqDias, horPdf, horTxt, dhFer, dhCls, dhTit, dhLbl, empC, TOLC, setSOB, resetCFS }
}
