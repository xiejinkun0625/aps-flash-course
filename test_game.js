// 轻量 DOM 桩：验证游戏核心交互逻辑（不涉及真实渲染）
const fs = require('fs'), vm = require('vm');
let failures = 0;
function ok(cond, msg) { console.log((cond ? '  OK  ' : ' FAIL ') + msg); if (!cond) failures++; }

function makeCL() {
  const s = new Set();
  return { add: x => s.add(x), remove: x => s.delete(x),
           contains: x => s.has(x), toggle: (x,f) => f ? s.add(x) : s.delete(x),
           get size(){return s.size;} };
}
function parseChildren(html) {
  const out = [];
  const re = /<(button|div)\b([^>]*)>/g; let m;
  while ((m = re.exec(html))) {
    const ds = {}; const ar = /data-([\w-]+)="([^"]*)"/g; let a;
    while ((a = ar.exec(m[2]))) ds[a[1]] = a[2];
    if (Object.keys(ds).length) out.push(new El('child', ds));
  }
  return out;
}
class El {
  constructor(id, ds) {
    this.id = id; this.dataset = ds || {}; this._html = ''; this.textContent = '';
    this.style = {}; this.classList = makeCL(); this.disabled = false; this.onclick = null;
  }
  set innerHTML(v) { this._html = String(v); this.children = parseChildren(this._html); }
  get innerHTML() { return this._html; }
  querySelectorAll(sel) {
    if (sel === '.opt') return this.children.filter(c => !c.disabled);
    if (sel === '.flip') return this.children;
    if (sel === '.boss' || sel === '.boss:not(:disabled)') return this.children.filter(c => !c.disabled);
    return [];
  }
  click() { if (this.onclick) this.onclick(); }
  appendChild(c) { (this._kids = this._kids || []).push(c); }
  addEventListener() {}
}
const els = {};
const getEl = id => (els[id] = els[id] || new El(id));
const screens = ['home','play','matchScreen','bossScreen','result','weakScreen'].map(x => { const e=getEl(x); e.id=x; return e; });
const sandbox = {
  console, Math, Date, JSON, String, Number, Array, Object, Set, RegExp, parseInt, parseFloat, isNaN,
  document: {
    getElementById: getEl,
    querySelectorAll: sel => sel === '.screen' ? screens : [],
    addEventListener: () => {},
    createElement: tag => new El(tag)
  },
  window: { scrollTo: () => {} },
  localStorage: { _d:{}, getItem(k){return this._d[k]||null;}, setItem(k,v){this._d[k]=v;} },
  setInterval: () => 1, clearInterval: () => {},
  setTimeout: fn => { sandbox.__timers.push(fn); return sandbox.__timers.length; }, clearTimeout: () => {},
  __timers: [],
  alert: m => sandbox.__alerts.push(m), confirm: () => true,
  __alerts: []
};
vm.createContext(sandbox);
const js = fs.readFileSync('_check.js','utf8');
vm.runInContext(js + '\n;globalThis.__T={S:()=>S,G:()=>G,DATA,DATA_OK:1,startQuiz,answer,nextQ,startMatch,flipCard,startBoss,bossAnswer,startReview,renderWeak,pickScope,hud,show,goHome};', sandbox);
const T = sandbox.__T;

console.log('=== 数据 ===');
ok(T.DATA.meta.n_knowledge===463 && T.DATA.meta.n_terms===337 && T.DATA.meta.n_cloze===216, '题库规模 463/337/216');
ok(Object.keys(T.S().cards).length===0, '初始存档为空');

console.log('\n=== 闪电速答 ===');
T.startQuiz('blitz','all');
ok(T.G().q.length===50, '生成 50 题');
ok(getEl('opts').children.length===4, '生成 4 个选项');
ok(getEl('opts').children.filter(c=>c.dataset.right==='1').length===1, '有且仅有 1 个正确项');
const before=T.S().ok, sc0=T.G().score;
const right=getEl('opts').children.find(c=>c.dataset.right==='1');
T.answer({v:right.textContent,ok:true},right,T.G().q[0]);
ok(T.G().score>sc0 && T.S().ok===before+1, '答对加分并计入统计');
ok(right.classList.contains('right'), '正确项高亮');
T.nextQ();
ok(T.G().idx===1, '下一题索引前进');

console.log('\n=== 数值狙击 ===');
T.startQuiz('cloze','all');
ok(T.G().q.length===10, '生成 10 题');
ok(getEl('qText').innerHTML.includes('blank'), '显示挖空');
ok(T.G().q[0].options.includes(T.G().q[0].answer), '答案在选项内');

console.log('\n=== 中英配对 ===');
T.startMatch();
ok(getEl('mCards').children.length===16, '16 张牌');
ok(T.G().pairs.length===8, '8 对术语');
const a=getEl('mCards').children[0], b=getEl('mCards').children.find(c=>c.dataset.i!=='0'&&T.G().cards[+c.dataset.i].pid===T.G().cards[0].pid);
T.flipCard(a); T.flipCard(b);
ok(T.G().flipped.length===2, '翻开两张');

console.log('\n=== Boss 战 ===');
T.startBoss('计算机视觉');
ok(T.G().q.length>0, 'Boss 题目非空');
ok(new Set(T.G().q.map(x=>x.kind)).size>=2, '混合多种题型');
ok(T.G().lives===3 && T.G().hp===100, '初始 3 命 100 HP');
const bo=getEl('opts').children.find(c=>c.dataset.right==='1');
T.bossAnswer({ok:true},bo,getEl('opts').children.map(c=>({ok:c.dataset.right==='1',v:c.textContent})),T.G().q[0]);
ok(T.G().hp<100, '答对造成伤害');
ok(typeof T.G().next==='function', '下一题回调就绪');

console.log('\n=== 每日复习 / 错题本 / 范围选择 ===');
T.startReview();
ok(T.G().q.length>0, '复习队列非空');
T.renderWeak();
ok(getEl('weakCount').textContent!=='', '错题本计数已渲染');
T.pickScope('blitz');
ok(T.G().mode==='pick' && getEl('scopeSel')!==undefined, '范围选择页就绪');
ok(getEl('nextBtn').textContent==='开始挑战', '按钮文案正确');

console.log('\n=== 存档 ===');
T.hud();
ok(getEl('xpv').textContent!=='', 'HUD 已刷新');
console.log('\n失败数:', failures);
process.exit(failures ? 1 : 0);
