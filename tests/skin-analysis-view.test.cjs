const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const context = {};
vm.runInNewContext(fs.readFileSync('app/static/js/customers/skin-analysis-view.js','utf8'),context);
const View = context.SkinAnalysisView;
const box = [10,20,30,40];
const typed = (id,type,probability,extra={}) => ({id,type,probability,reliable:true,tier:'A',bbox:box,...extra});
const ids = rows => Array.from(rows,row=>row.id);

test('confirmed types use clear Vietnamese names, not generic treatment advice',()=>{
  const names={closed_comedo:'Mụn đầu trắng',open_comedo:'Mụn đầu đen',papule:'Mụn sẩn viêm',pustule:'Mụn mủ',nodule:'Mụn bọc'};
  for(const [type,name] of Object.entries(names)) {
    const info=View.describeLesion(typed(1,type,.96));
    assert.equal(info.name,name);assert.equal(info.confidence,.96);assert.equal(info.scope,'type');
  }
});
test('uncertain types show only their supplied group, even when a subtype guess exists',()=>{
  for(const [group,name] of [['inflammatory','Mụn viêm'],['non_inflammatory','Mụn không viêm']]) {
    const info=View.describeLesion({tier:'B',type:null,group,probability:.88,reliable:false,guess_type:'pustule',guess_probability:.99,low_confidence:true});
    assert.equal(info.name,name);assert.equal(info.scope,'group');assert.equal(info.confidence,.88);
    assert.ok(!info.name.includes('mủ'));
  }
});
test('missing or invalid guesses stay neutral, never assigned non-inflammatory by default',()=>{
  for(const lesion of [{},{tier:'C',group:'inflammatory',probability:.99},{guess_type:'papule',guess_probability:2},{guess_type:'alien',guess_probability:.99},{type:'invalid',probability:.99,reliable:true}]) {
    const info=View.describeLesion(lesion);assert.equal(info.name,'Chưa rõ nhóm mụn');assert.equal(info.confidence,null);
  }
});
test('tier C and legacy guesses suggest a broad group, without naming the tentative subtype',()=>{
  for(const [type,name] of [['papule','Mụn viêm'],['pustule','Mụn viêm'],['open_comedo','Mụn không viêm'],['closed_comedo','Mụn không viêm']]) {
    const info=View.describeLesion({tier:'C',type:null,reliable:false,guess_type:type,guess_probability:.8});
    assert.equal(info.name,name);assert.equal(info.confidence,null);assert.equal(info.rankingScore,.8);
    assert.equal(info.note,'Phân nhóm tham khảo, chưa rõ loại');
  }
});
test('confirmed classifications rank first; tentative groups rank by their own internal scores',()=>{
  const rows=[{id:1,tier:'C'},
    {id:2,tier:'C',guess_type:'papule',guess_probability:.95},
    {id:3,tier:'C',guess_type:'open_comedo',guess_probability:.75},
    typed(4,'pustule',.7)];
  assert.deepEqual(ids(View.sortDetail(rows)),[4,2,3,1]);
});
test('uncertain demo/legacy types can only suggest a group without claiming type confidence',()=>{
  const info=View.describeLesion(typed(1,'pustule',.95,{reliable:false,low_confidence:true}));
  assert.equal(info.name,'Mụn viêm');assert.equal(info.confidence,null);assert.equal(info.scope,'group');
});
test('confidence sort is descending, invalid/guess-only scores last, ties keep original id',()=>{
  const rows=[typed(1,'papule',.6),typed(2,'papule',.95),typed(3,'papule',.95),
    {id:4,tier:'C',guess_type:'papule',probability:.999},
    {id:5,tier:'B',group:'non_inflammatory',probability:.97},typed(6,'papule',NaN),typed(7,'papule',1.5)];
  assert.deepEqual(ids(View.sortDetail(rows)),[5,2,3,1,4,6,7]);
  assert.deepEqual(ids(rows),[1,2,3,4,5,6,7]);
});
test('overview has five highest ranked lesions and matching pins without changing IDs or scores',()=>{
  const rows=Array.from({length:12},(_,i)=>typed(i+1,'open_comedo',(i+1)/13));
  const data={lesions:rows};assert.equal(View.TOP_POINTS,5);
  assert.deepEqual(ids(View.topPoints(rows)),[12,11,10,9,8]);
  assert.deepEqual(ids(View.visiblePoints(data,{})),[12,11,10,9,8]);
  assert.equal(rows[11].probability,12/13);assert.equal(rows[11].id,12);
  assert.equal(View.visiblePoints(data,{showAll:true}).length,12);
});
test('missing or malformed boxes never create bogus markers or get replaced by lower ranked spots',()=>{
  const rows=[typed(1,'papule',.99,{bbox:null}),typed(2,'papule',.98,{bbox:[1,1,1,2]}),typed(3,'papule',.97,{bbox:[1,2,Infinity,4]}),typed(4,'papule',.96),typed(5,'papule',.95),typed(6,'papule',.94)];
  assert.deepEqual(ids(View.visiblePoints({lesions:rows},{})),[4,5]);
  assert.deepEqual(ids(View.visiblePoints({lesions:rows},{showAll:true})),[4,5,6]);
});
test('all details remain reachable in a large result, with neutral unknowns last',()=>{
  const rows=Array.from({length:137},(_,i)=>i%3 ? typed(i+1,'papule',(i%50)/50) : ({id:i+1,type:null,probability:null}));
  const sorted=View.sortDetail(rows), seen=new Set();
  for(let shown=View.PAGE_SIZE;;shown+=View.PAGE_SIZE) {
    sorted.slice(0,shown).forEach(row=>seen.add(row.id));if(shown>=sorted.length)break;
  }
  assert.equal(seen.size,137);assert.ok(sorted.slice(-46).every(row=>View.describeLesion(row).confidence===null));
  assert.equal(View.topPoints([]).length,0);assert.equal(View.topPoints([typed(1,'papule',.9)]).length,1);
});
test('HTML escaping protects all dynamically rendered labels',()=>{
  assert.equal(View.escapeHtml('<img src=x onerror="a">&\''),'&lt;img src=x onerror=&quot;a&quot;&gt;&amp;&#39;');
  assert.equal(View.escapeHtml(null),'');
});
