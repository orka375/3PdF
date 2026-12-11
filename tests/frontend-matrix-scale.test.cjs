const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname,'..','3PdF-Grundgeruest.html'),'utf8');
const source = require('./app-source.cjs')(html);
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup() {
  const handlers = {}, elements = {};
  const content = {querySelector: selector => elements[selector] || null, querySelectorAll:() => [],
    addEventListener:(key,fn) => (handlers[key] ||= []).push(fn)};
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, console,
    crypto:require('node:crypto').webcrypto,
    document:{cookie:'',hidden:false,addEventListener(){},elementFromPoint:()=>null,
      querySelector:selector => selector === '#map-symbol-catalog' ? {textContent:catalogue} : selector === '.views' ? {addEventListener(){}} : content,
      querySelectorAll:()=>[],documentElement:{getAttribute:()=>null,hasAttribute:()=>false}},
    localStorage:{getItem(){return null;},setItem(){}},window:{getSelection:()=>null}
  });
  vm.runInContext(source,context);
  const run = code => vm.runInContext(code,context);
  run("render=()=>{};view='kp';section='matrix';matrixDate='2026-12-31';matrixDayCount=7;data.entries=[];data.todos=[];");
  return {run,handlers,elements,context};
}

test('presets select exact single-day and two-day windows, and free zoom keeps the extensible week', () => {
  const {run}=setup();
  run("setMatrixTimeMode('24h')");
  assert.equal(run('matrixDayCount'),1);
  assert.equal(run('matrixWindow().span'),1440);
  assert.equal(run('matrixWindow().start'),run('matrixDayStart(matrixDate)'));
  run("setMatrixTimeMode('daytime')");
  assert.equal(run('matrixWindow().span'),1080);
  assert.equal(run('matrixWindow().start-matrixDayStart(matrixDate)'),300);
  assert.equal(run('matrixWindow().end-matrixDayStart(matrixDate)'),1380);
  assert.match(run('matrixRulerHours()'),/05:00/);
  assert.doesNotMatch(run('matrixRulerHours()'),/00:00/);
  run("setMatrixTimeMode('today-tomorrow')");
  assert.equal(run('matrixDate'),run('zurichDate()'));
  assert.equal(run('matrixDayCount'),2);
  assert.equal(run('matrixWindow().span'),2880);
  run("setMatrixTimeMode('zoom')");
  assert.equal(run('matrixDayCount'),7);
  assert.equal(run('matrixWindow().span'),10080);
});

test('daytime bars, pointer placement and drag preview use the same 05:00–23:00 scale', () => {
  const {run,handlers}=setup();
  run(`setMatrixTimeMode('daytime');
    const testEntry={id:'active',kind:'zeitblock',title:'Aktiv',category:'Führung',block:'Allgemein',unit:'',date:matrixDate,start:'04:00',end:'06:00',createdBy:'Kp Kdt'};
    data.entries=[testEntry,{...testEntry,id:'night',title:'Nacht',start:'23:00',end:'24:00'}];`);
  const output=run('matrixTimeline(true)');
  assert.match(output,/data-open-entry="active"/);
  assert.doesNotMatch(output,/data-open-entry="night"/);
  const bar=run("matrixBar({entry:testEntry,...matrixEntryTimes(testEntry)},0,'blau')");
  assert.match(bar,/left:0%/);
  assert.ok(Math.abs(Number(bar.match(/width:([\d.]+)%/)[1])-100/18)<1e-9);
  run("const testTrack={dataset:{category:'Führung',unit:'',lane:''},getBoundingClientRect:()=>({left:100,width:1080})};");
  assert.equal(run('matrixPoint(testTrack,100).start'),300);
  assert.equal(run('matrixPoint(testTrack,640).start'),840);
  assert.equal(run('matrixPoint(testTrack,1180).start'),1375);
  run(`const dragEntry={...testEntry,start:'08:00',end:'09:00'};
    matrixDrag={id:1,track:testTrack,button:{style:{}},entry:dragEntry,origin:matrixPoint(testTrack,280),range:matrixEntryTimes(dragEntry),x:280,y:0};`);
  handlers.pointermove.forEach(fn=>fn({pointerId:1,clientX:340,clientY:0}));
  assert.equal(run('matrixDayParts(matrixDrag.next.start).time'),'09:00');
  assert.equal(run('matrixDayParts(matrixDrag.next.end).time'),'10:00');
  assert.ok(Math.abs(parseFloat(run('matrixDrag.button.style.left'))-100*4/18)<1e-9);
});

test('day arrows cross month/year boundaries and ignore text inputs, modifiers and open dialogs', () => {
  const {run,handlers,elements}=setup();
  run("setMatrixTimeMode('24h');shiftMatrixDay(1)");
  assert.equal(run('matrixDate'),'2027-01-01');
  run('shiftMatrixDay(-1)');assert.equal(run('matrixDate'),'2026-12-31');
  const key=(extra={}) => handlers.keydown.forEach(fn=>fn({key:'ArrowRight',target:{closest:()=>null,hasAttribute:()=>false},preventDefault(){},...extra}));
  key();assert.equal(run('matrixDate'),'2027-01-01');
  key({target:{closest:()=>({}),hasAttribute:()=>false}});assert.equal(run('matrixDate'),'2027-01-01');
  key({altKey:true});assert.equal(run('matrixDate'),'2027-01-01');
  elements['dialog[open]']={open:true};key();assert.equal(run('matrixDate'),'2027-01-01');
  delete elements['dialog[open]'];
  handlers.click.forEach(fn=>fn({target:{matches:()=>false,closest:()=>({dataset:{matrixDayShift:'-1'},hasAttribute:()=>false})}}));
  assert.equal(run('matrixDate'),'2026-12-31');
});

test('zoom reaches 5 percent, preserves the horizontal time anchor and declutters hour labels', () => {
  const {run,elements}=setup();
  let dayWidth=1184;
  const day={getBoundingClientRect:()=>({width:dayWidth})};
  const hourRow={innerHTML:''}, attrs={};
  const timeline={style:{setProperty:(key,value)=>{dayWidth=parseFloat(value)*16;}},setAttribute:(key,value)=>{attrs[key]=value;},querySelectorAll:()=>[hourRow],querySelector:()=>null};
  const viewport={scrollLeft:592,querySelector:()=>day};
  elements['.timeline-scroll']=viewport;elements['.matrix-timeline']=timeline;elements['#zoom-value']={};
  run('applyMatrixZoom(50)');
  assert.equal(viewport.scrollLeft,296);
  run('applyMatrixZoom(5)');
  assert.equal(run('zoom'),5);
  assert.equal(attrs['data-matrix-compact'],'true');
  assert.equal((hourRow.innerHTML.match(/\d\d:00/g)||[]).length,2);
  assert.match(run('matrix(true)'),/min="5" max="250"/);
  run('applyMatrixZoom(999)');assert.equal(run('zoom'),250);
  run("matrixTimeMode='24h';applyMatrixZoom(5)");assert.equal(run('zoom'),250);
});

test('fixed presets never grow through horizontal scrolling and stay fixed after selecting a date', () => {
  const {run,handlers}=setup();
  run("setMatrixTimeMode('today-tomorrow')");
  const viewport={classList:{contains:()=>true},scrollLeft:20,scrollWidth:1000,clientWidth:900};
  handlers.scroll.forEach(fn=>fn({target:viewport}));
  assert.equal(run('matrixDayCount'),2);
  handlers.change.forEach(fn=>fn({target:{value:'2027-01-03',dataset:{},hasAttribute:key=>key==='data-matrix-date'}}));
  assert.equal(run('matrixDate'),'2027-01-03');
  assert.equal(run('matrixDayCount'),2);
  run("setMatrixTimeMode('daytime');moveMatrixToEntry('2027-01-10')");
  assert.equal(run('matrixDate'),'2027-01-10');
  assert.equal(run('matrixDayCount'),1);
});
