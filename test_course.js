const fs=require('fs'),vm=require('vm');
let fail=0;function ok(c,m){console.log((c?'  OK  ':' FAIL ')+m);if(!c)fail++;}
function CL(){const s=new Set();return{add:x=>s.add(x),remove:x=>s.delete(x),contains:x=>s.has(x),toggle:(x,f)=>f?s.add(x):s.delete(x)};}
function parseKids(html){const out=[],re=/<(button|div)\b([^>]*)>/g;let m;
  while((m=re.exec(html))){const ds={},ar=/data-([\w-]+)="([^"]*)"/g;let a;
    while((a=ar.exec(m[2])))ds[a[1]]=a[2];out.push(new El('child',ds));}return out;}
class El{constructor(id,ds){this.id=id;this.dataset=ds||{};this._html='';this.textContent='';this.style={};this.classList=CL();this.children=[];this.onclick=null;}
  set innerHTML(v){this._html=String(v);this.children=parseKids(this._html);}
  get innerHTML(){return this._html;}
  querySelectorAll(sel){return this.children.filter(c=>sel==='.opt'?c.textContent&&c.textContent.startsWith(''):(sel==='.sortitem'?true:!c.disabled));}
  appendChild(c){this.children.push(c);}click(){if(this.onclick)this.onclick();}addEventListener(){}}
const els={},getEl=id=>(els[id]=els[id]||new El(id));
const screens=['homeScreen','detailScreen','playScreen'].map(x=>{const e=getEl(x);e.id=x;return e;});
const sb={console,Math,Date,JSON,String,Number,Array,Object,Set,RegExp,parseInt,parseFloat,isNaN,
 document:{getElementById:getEl,querySelectorAll:s=>s==='.screen'?screens:[],addEventListener:()=>{},createElement:t=>new El(t),body:{appendChild:()=>{}}},
 window:{scrollTo:()=>{},innerWidth:1200,innerHeight:800},localStorage:{_d:{},getItem(k){return this._d[k]||null;},setItem(k,v){this._d[k]=v;}},
 setTimeout:fn=>1,clearTimeout:()=>{},alert:m=>sb.__a.push(m),confirm:()=>true,__a:[]};
vm.createContext(sb);
vm.runInContext(fs.readFileSync('_course_check.js','utf8')+
 '\n;globalThis.__T={S:()=>S,G:()=>G,DATA,renderHome,openCourse,startPlay,render,answer,checkFlow,next,finish,mask,makeOpts};',sb);
const T=sb.__T;

console.log('=== 数据 ===');
ok(T.DATA.courses.length===32,'32 门课');
ok(T.DATA.meta.n_concept>700&&T.DATA.meta.n_number>200&&T.DATA.meta.n_term>300,'细颗粒卡数: 概念'+T.DATA.meta.n_concept+' 数值'+T.DATA.meta.n_number+' 术语'+T.DATA.meta.n_term);
ok(T.DATA.courses.every(c=>c.intro&&c.paras.length>0),'每科都有讲解大纲');

console.log('\n=== 科目地图 ===');
ok(getEl('courseGrid').children.filter(c=>c.dataset.n).length===32,'32 张科目卡');
ok(getEl('filters').children.length>=6,'分类筛选渲染');
const cv=T.DATA.courses.find(c=>c.name==='计算机视觉');
ok(cv.counts.concept>=20&&cv.counts.term>0,'计算机视觉细颗粒统计已生成');

console.log('\n=== 进入科目 ===');
T.openCourse('计算机视觉');
ok(T.G().course.name==='计算机视觉','科目上下文正确');
ok(getEl('cModes').children.filter(c=>c.dataset.k).length===5,'5 种玩法卡片');
ok(getEl('cIntro').textContent.length>50,'课程大纲简介显示');

console.log('\n=== 概念理解玩法 ===');
T.startPlay('concept','概念理解');
ok(T.G().q.length>0,'概念题生成 '+T.G().q.length+' 道');
ok(getEl('playBody').innerHTML.includes('补全'),'题干渲染');
ok(T.mask('灰度化按人眼感知0.299加权').includes('____'),'挖空函数工作');

console.log('\n=== 术语玩法 ===');
T.startPlay('term','中英术语');
ok(T.G().q.length>0,'术语题生成');
const q=T.G().q[0],ans=q.en;
const opts=T.makeOpts(ans,cv.term.map(x=>x.en),'en');
ok(opts.length===4&&opts.includes(ans),'四选项含正确答案');

console.log('\n=== 数值玩法 ===');
T.startPlay('number','数值填空');
ok(T.G().q.length>0,'数值题生成');
ok(T.G().q[0].answer&&T.G().q[0].before,'数值卡字段完整');

console.log('\n=== 流程排序玩法 ===');
T.startPlay('flow','主线排序');
ok(T.G().q.length===1&&T.G().q[0].items.length>0,'流程排序题生成');
ok(T.G().flowOrder.length===T.G().q[0].items.length,'乱序后条目数一致');

console.log('\n=== 答题与讲解 ===');
T.startPlay('concept','概念理解');
const it=T.G().q[0],a=it.answer;
const fake={textContent:'A. '+a,classList:CL(),disabled:false};
T.answer(a,fake,a,it);
ok(getEl('know').style.display==='block','答后显示完整讲解');
ok(getEl('fb').className.includes('good'),'反馈正确');
ok(T.G().ok===1,'计分正确');

console.log('\n=== 通关进度 ===');
T.G().idx=T.G().q.length-1;T.finish();
const key='计算机视觉:concept';
ok(T.S().done[key]===true||T.G().ok<T.G().q.length*0.6,'达标后记录通关（或按比例未达标）');

console.log('\n失败数:',fail);process.exit(fail?1:0);
