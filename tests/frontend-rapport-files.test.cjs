const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname,'..','3PdF-Grundgeruest.html'),'utf8');
const source = require('./app-source.cjs')(html);
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup(server = true) {
  const stored = new Map(), handlers = {}, blobs = new Map();
  const error={textContent:''},progress={textContent:''},list={innerHTML:''};
  const input={files:[],disabled:false},button={disabled:false};
  const dialog={dataset:{},innerHTML:'',open:false,isConnected:true,showModal(){this.open=true;},close(){this.open=false;},
    querySelector:key=>({'[data-rapport-files-error]':error,'[data-rapport-files-progress]':progress,'[data-rapport-files-list]':list}[key]),
    querySelectorAll:()=>[input,button]};
  const form={dataset:{pointId:'p'},resets:0,closest:()=>dialog,querySelector:()=>input,reset(){this.resets++;}};
  const content={querySelector:key=>key==='[data-rapport-files-dialog]' ? dialog : null,querySelectorAll:()=>[],
    addEventListener:(name,fn)=>(handlers[name] ??=[]).push(fn)};
  const context=vm.createContext({structuredClone,Intl,Date,URL,URLSearchParams,console,
    crypto:require('node:crypto').webcrypto,
    document:{cookie:'csrftoken=token',addEventListener(){},querySelector:key=>key==='#map-symbol-catalog'?{textContent:catalogue}:content,
      querySelectorAll:()=>[],documentElement:{getAttribute:()=>null,hasAttribute:()=>server}},
    localStorage:{getItem:key=>stored.get(key),setItem:(key,value)=>stored.set(key,value)},
    FormData:class{constructor(){this.values={};} append(key,value){this.values[key]=value;}},
    DataTransfer:class{constructor(){this.files=[];this.items={add:file=>this.files.push(file)};}}
  });
  vm.runInContext(source,context);
  const run=code=>vm.runInContext(code,context);
  run(`render=()=>{}; view='zug';previewUnit='Ambos';section='rapports';rapportSelected='r';rapportSection='d1';
    data.rapports=[{id:'r',title:'Wochenrapport',date:'2026-12-11',template:'kprap',fileCount:0,filesFolderId:''}];
    data.rapportPoints={r:[{id:'p',owner:'Ambos',section:'d1',topic:'Allgemeines',text:'Material prüfen',version:1,todoId:'task',files:[]},
      {id:'other',owner:'Ambos',section:'d1',topic:'Allgemeines',text:'Zweiter Punkt',version:1,files:[]}]};`);
  context.mockStore=async(_,operation)=>operation({put:(blob,id)=>blobs.set(id,blob),get:id=>blobs.get(id)});
  context.form=form;
  run('missionFileStore=mockStore;openRapportPointFiles("p");');
  return {context,run,input,button,dialog,form,error,progress,list,stored,blobs,handlers};
}

test('own points offer uploads and all readers can open existing file attachments',()=>{
  const {run,dialog}=setup();
  assert.match(dialog.innerHTML,/data-rapport-files-upload/);
  assert.match(dialog.innerHTML,/für alle Benutzer sichtbar/);
  assert.match(run('rapportsPage()'),/data-rapport-point-files="p"/);
  run("data.rapportPoints.r[0].owner='Kp Kdt';data.rapportPoints.r[0].section='review';data.rapportPoints.r[0].files=[{id:'f',name:'<plan>.txt',size:1,folderId:'folder'}];openRapportPointFiles('p');");
  assert.doesNotMatch(dialog.innerHTML,/data-rapport-files-upload/);
  assert.match(dialog.innerHTML,/&lt;plan&gt;\.txt/);
  assert.match(dialog.innerHTML,/\/api\/files\/f\/download\//);
  assert.match(dialog.innerHTML,/data-rapport-share-folder="folder"/);
});

test('point upload keeps presentation, selected section, other points and existing ToDo intact',async()=>{
  const {run,context,input,form,list}=setup();
  run('rapportPresenting=true;rapportSlideIndex=4;');
  input.files=[{name:'plan.txt',size:3}];
  const calls=[];
  context.fetch=async(url,options)=>{
    calls.push({url,options});
    const file={id:'f',name:'plan.txt',size:3,folderId:'point-folder'};
    return {ok:true,json:async()=>({file,point:{...run('data.rapportPoints.r[0]'),files:[file]},
      report:{...run('data.rapports[0]'),fileCount:1,filesFolderId:'report-folder'}})};
  };
  await run('uploadRapportPointFiles(form)');
  assert.equal(calls[0].url,'/api/files/');
  assert.equal(calls[0].options.body.values.rapportPoint,'p');
  assert.equal(calls[0].options.headers['X-CSRFToken'],'token');
  assert.equal(run('rapportPresenting'),true);
  assert.equal(run('rapportSlideIndex'),4);
  assert.equal(run('rapportSection'),'d1');
  assert.equal(run('data.rapportPoints.r.length'),2);
  assert.equal(run('data.rapportPoints.r[0].todoId'),'task');
  assert.equal(run('data.rapports[0].fileCount'),1);
  assert.match(list.innerHTML,/plan\.txt/);
  assert.equal(form.resets,1);
  assert.equal(run('rapportBusy'),false);
});

test('file overview is expandable on each rapport row and links directly to the report folder',async()=>{
  const {run,context}=setup();
  context.fetch=async()=>({ok:true,json:async()=>({report:{...run('data.rapports[0]'),fileCount:1,filesFolderId:'folder'},
    files:[{id:'f',name:'Anhang.txt',size:123,folderId:'nested',section:'D+1',owner:'Ambos',topic:'D+1'}]})});
  await run("loadRapportFileOverview('r')");
  assert.equal(run('rapportSelected'),'');
  const page=run('rapportsPage()');
  assert.match(page,/Dateien \(1\)/);
  assert.match(page,/Anhang\.txt/);
  assert.match(page,/D\+1 \/ Ambos \/ D\+1/);
  assert.match(page,/Rapportordner im Share/);
  await run("loadRapportFileOverview('r')");
  assert.equal(run('rapportFilesOverviewId'),'');
});

test('upload limit and partial failure keep only remaining files ready for retry',async()=>{
  const {run,context,input,error,form,progress,button}=setup();
  input.files=[{name:'large',size:50*1024*1024+1}];
  await run('uploadRapportPointFiles(form)');
  assert.match(error.textContent,/50 MB/);
  assert.equal(form.resets,0);
  input.files=[{name:'a',size:1},{name:'b',size:1}];
  let count=0;
  context.fetch=async()=>++count===1 ? {ok:true,json:async()=>({point:{...run('data.rapportPoints.r[0]'),files:[{id:'a',name:'a',size:1}]},
    report:{...run('data.rapports[0]'),fileCount:1}})} : {ok:false,status:503,json:async()=>({error:'Speicher nicht verfügbar'})};
  await run('uploadRapportPointFiles(form)');
  assert.match(error.textContent,/Speicher nicht verfügbar/);
  assert.equal(input.files.length,1);
  assert.equal(input.files[0].name,'b');
  assert.match(progress.textContent,/1 von 2/);
  assert.equal(button.disabled,false);
  assert.equal(run('rapportBusy'),false);
});

test('guest uploads create the same hierarchy and are visible in the shared library and report overview',async()=>{
  const {run,input,blobs,stored}=setup(false);
  input.files=[{name:'Übung.txt',size:3}];
  await run('uploadRapportPointFiles(form)');
  assert.equal(blobs.size,1);
  assert.equal(run('data.sharedFolders.length'),6);
  assert.equal(run('data.sharedFolders[0].name'),'Rapporte');
  assert.equal(run('data.sharedFiles[0].pointId'),'p');
  const folder=run('data.sharedFiles[0].folder');
  assert.match(run(`JSON.stringify(shareLocalSnapshot(${JSON.stringify(folder)}))`),/Übung\.txt/);
  assert.equal(run('localRapportFiles(data.rapports[0]).length'),1);
  assert.equal(run('rapportFileCount(data.rapports[0])'),1);
  run('rapportSelected="";');
  assert.match(run('rapportsPage()'),/Dateien \(1\)/);
  assert.equal(JSON.parse([...stored.values()][0]).sharedFiles.length,1);
});

test('failed overview requests stay retryable and never display stale local files',async()=>{
  const {run,context}=setup();
  context.fetch=async()=>({ok:false,status:503,json:async()=>({error:'Nicht erreichbar'})});
  await run("loadRapportFileOverview('r')");
  assert.match(run('rapportsPage()'),/Nicht erreichbar/);
  assert.match(run('rapportsPage()'),/Dateien aktualisieren/);
  assert.equal(run('rapportFilesOverviews.r.files.length'),0);
});
