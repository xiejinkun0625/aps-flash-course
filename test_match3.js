const fs=require('fs'),vm=require('vm');
let fail=0;function ok(c,m){console.log((c?'  OK  ':' FAIL ')+m);if(!c)fail++;}
function CL(){const s=new Set();return{add:x=>s.add(x),remove:x=>s.delete(x),contains:x=>s.has(x),toggle:(x,f)=>f?s.add(x):s.delete(x)};}
function parseKids(html){const out=[],re=/<(button|div)\b([^>]*)>/g;let m;
  while((m=re.exec(html))){const ds={},ar=/data-([\w-]+)="([^"]*)"/g;let a;
    while((a=ar.exec(m[2])))ds[a[1]]=a[2];
    const el=new El('child',ds);if(/\bdisabled\b/.test(m[2]))el.disabled=true;out.push(el);}
  return out;}
class El{constructor(id,ds){this.id=id;this.dataset=ds||{};this._html='';this.textContent='';this.className='';
  this.style={};this.classList=CL();this.disabled=false;this.onclick=null;this.children=[];}
  set innerHTML(v){this._html=String(v);this.children=parseKids(this._html);}
  get innerHTML(){return this._html;}
  querySelectorAll(sel){return this.children.filter(c=>!sel.includes(':not(:disabled)')||!c.disabled);}
  appendChild(c){this.children.push(c);}click(){if(this.onclick)this.onclick();}addEventListener(){}}
const els={},getEl=id=>(els[id]=els[id]||new El(id));
const screens=['mapScreen','gameScreen'].map(x=>{const e=getEl(x);e.id=x;return e;});
const sb={console,Math,Date,JSON,String,Number,Array,Object,Set,RegExp,parseInt,parseFloat,isNaN,
  document:{getElementById:getEl,querySelectorAll:s=>s==='.screen'?screens:[],addEventListener:()=>{},createElement:t=>new El(t),body:{appendChild:()=>{}}},
  window:{scrollTo:()=>{}},localStorage:{_d:{},getItem(k){return this._d[k]||null;},setItem(k,v){this._d[k]=v;}},
  setInterval:()=>1,clearInterval:()=>{},setTimeout:fn=>1,clearTimeout:()=>{},
  alert:m=>sb.__a.push(m),confirm:()=>true,__a:[]};
vm.createContext(sb);
vm.runInContext(fs.readFileSync('_check.js','utf8')+
  '\n;globalThis.__T={S:()=>S,G:()=>G,DATA,cfg,genPairs,startLevel,pick,win,fail,useHint,useUndo,useShuffle,showMap,renderBoard,renderSlots};',sb);
const T=sb.__T;

console.log('=== 题库 ===');
ok(T.DATA.meta.n_knowledge===463&&T.DATA.meta.n_terms===337&&T.DATA.meta.n_cloze===216,'题库 463/337/216');

console.log('\n=== 关卡地图 ===');
ok(getEl('lvGrid').children.length>=29,'关卡卡片渲染（桩按 data-n 计数）');
ok(getEl('lvGrid').children.filter(c=>c.disabled).length===29,'初始仅第 1 关解锁');
ok(T.cfg(1).pairs===5&&T.cfg(1).layers===1,'第 1 关：5 对 / 1 层');
ok(T.cfg(15).layers===3,'第 15 关：3 层');
ok(T.cfg(3).kind==='cloze','第 3 关：数值配对');

console.log('\n=== 配对生成 ===');
const ps=T.genPairs(1);
ok(ps.length===5,'生成 5 对');
ok(ps.every(p=>p.l&&p.r&&p.pid),'每对都有两侧与 pid');
ok(new Set(ps.map(p=>p.pid)).size===5,'pid 不重复');

console.log('\n=== 开始关卡 ===');
T.startLevel(1);
ok(T.G().blocks.length===10,'棋盘 10 块');
ok(T.G().blocks.every(b=>!b.removed),'初始无消除');
ok(getEl('board').children.length===10,'棋盘渲染 10 块');
ok(getEl('goal').textContent==='剩余 5 对','目标显示 5 对');
const a=T.G().blocks[0],b=T.G().blocks.find(x=>x.pid===a.pid&&x.side!==a.side);
ok(!!b,'能找到配对块');

console.log('\n=== 配对消除 ===');
const i1=T.G().blocks.indexOf(a),i2=T.G().blocks.indexOf(b);
T.pick(i1);ok(T.G().slots.length===1,'点一块进槽位');
T.pick(i2);ok(T.G().slots.length===0,'配对后槽位清空');
ok(T.G().score>0,'配对得分 > 0');
ok(T.G().combo===1,'连击 +1');

console.log('\n=== 道具 ===');
const n0=T.S().items.hint;T.useHint();
ok(T.S().items.hint===n0-1,'提示扣次数');
ok(T.G().blocks.some(x=>x.hint),'提示高亮一对');
const u0=T.S().items.undo;T.useUndo();
ok(T.S().items.undo===u0,'空槽位撤回不扣次数');
// 放一块再撤回
const alive=T.G().blocks.findIndex(x=>!x.removed&&!x.covered);
if(alive>=0){T.pick(alive);const n=T.G().slots.length,u1=T.S().items.undo;T.useUndo();ok(T.G().slots.length===Math.max(0,n-1),'撤回把槽位块放回棋盘');ok(T.S().items.undo===u1-1,'有槽位时撤回扣次数');}
const sf0=T.S().items.shuffle;T.useShuffle();
ok(T.S().items.shuffle===sf0-1,'洗牌扣次数');

console.log('\n=== 通关与存档 ===');
T.G().blocks.forEach(x=>x.removed=true);
T.win();
ok(T.S().lv===2,'通关后解锁第 2 关');
ok((T.S().stars[1]||0)>=1,'第 1 关获得星级');
ok(T.S().coins>0,'获得金币');

console.log('\n失败数:',fail);process.exit(fail?1:0);
