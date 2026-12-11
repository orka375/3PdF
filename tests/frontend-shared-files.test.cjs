const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = require('./app-source.cjs')(html);
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup(server = true) {
  const handlers = {}, stored = new Map(), calls = [];
  const error = {textContent:''}, progress = {textContent:''}, list = {innerHTML:''};
  const content = {querySelector: key => ({'[data-share-error]':error, '[data-share-progress]':progress, '[data-share-list]':list}[key] || null),
    querySelectorAll:() => [], addEventListener:(name,fn) => (handlers[name] ??= []).push(fn)};
  const snapshot = {folder:'', path:[], folders:[{id:'folder-a', name:'Ausbildung', createdAt:'2026-12-11T10:00:00Z', createdBy:'Ambos'}],
    files:[{id:'file-a', name:'Plan <2026>.pdf', size:4000, createdAt:'2026-12-11T10:00:00Z', createdBy:'Bivio'}], canDelete:false, maxFileBytes:50*1024*1024};
  const blobs = new Map();
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, console,
    crypto:require('node:crypto').webcrypto,
    window:{confirm:()=>true},
    document:{cookie:'csrftoken=test',addEventListener(){},querySelector:key => key === '#map-symbol-catalog' ? {textContent:catalogue} : content,
      querySelectorAll:()=>[],documentElement:{getAttribute:()=>null,hasAttribute:()=>server}},
    localStorage:{getItem:key=>stored.get(key),setItem:(key,value)=>stored.set(key,value)},
    FormData:class {
      constructor(form) { this.values = {...form?.values}; }
      get(key) { return this.values[key] ?? null; }
      append(key,value) { this.values[key]=value; }
    },
    fetch:async (url, options={}) => { calls.push({url,options}); return {ok:true,json:async()=>structuredClone(snapshot)}; }
  });
  vm.runInContext(source,context);
  const run = code => vm.runInContext(code,context);
  run("render=()=>{}; section='files'; view='zug';previewUnit='Ambos';");
  context.localStore = async (_, operation) => operation({put:(blob,id)=>blobs.set(id,blob), get:id=>blobs.get(id), delete:id=>blobs.delete(id)});
  run('missionFileStore=localStore;');
  function form(values={}) {
    const input = {files:[]};
    return {values, input, resets:0, querySelector:()=>input, reset(){this.resets++;}, hasAttribute:()=>false};
  }
  return {run,context,calls,stored,error,progress,list,handlers,snapshot,blobs,form};
}

test('shared library lists the same names for every role and safely escapes markup', async () => {
  const {run} = setup();
  await run('loadSharedFiles()');
  for (const role of ['kp','zug','admin']) {
    run(`view=${JSON.stringify(role)};`);
    const page = run('sharedFilesPage()');
    assert.match(page, /Plan &lt;2026&gt;\.pdf/);
    assert.match(page, /Ausbildung/);
    assert.match(page, /\/api\/files\/file-a\/download\//);
    assert.doesNotMatch(page, /data-share-delete/);
    assert.doesNotMatch(page, /Bearbeiten<|Umbenennen</);
  }
  run('shareSnapshot.canDelete=true;');
  assert.match(run('shareRows()'), /data-share-delete="file"/);
  run("shareQuery='2026';");
  assert.doesNotMatch(run('shareRows()'), /Ausbildung/);
});

test('folder navigation loads the shared API, builds breadcrumb and recovers from missing folders', async () => {
  const {run,context,calls,snapshot} = setup();
  snapshot.folder='nested';snapshot.path=[{id:'parent',name:'Material'},{id:'nested',name:'Woche 1'}];
  await run("loadSharedFiles('nested')");
  assert.equal(calls[0].url,'/api/files/?folder=nested');
  assert.match(run('sharedFilesPage()'), /aria-label="Ordnerpfad"/);
  assert.match(run('sharedFilesPage()'), /data-share-open="parent"/);
  context.fetch=async()=>({ok:false,status:404,json:async()=>({error:'Ordner nicht gefunden.'})});
  await run("loadSharedFiles('missing')");
  assert.match(run('sharedFilesPage()'), /Ordner nicht gefunden/);
  assert.match(run('sharedFilesPage()'), /data-share-open=""/);
  assert.equal(run('shareSnapshot'),null);
});

test('folder creation validates the name and preserves entered text on conflicts', async () => {
  const {run,context,calls,form,error}=setup();await run('loadSharedFiles()');
  context.testForm=form({name:'../bad'});
  await run('createSharedFolder(testForm)');
  assert.equal(calls.length,1);
  assert.match(error.textContent,/gültigen Ordnernamen/);
  context.testForm=form({name:'Aufträge'});
  await run('createSharedFolder(testForm)');
  assert.equal(JSON.parse(calls[1].options.body).name,'Aufträge');
  assert.equal(calls[1].options.headers['X-CSRFToken'],'test');
  context.fetch=async()=>({ok:false,status:409,json:async()=>({error:'Name bereits vorhanden'})});
  await run('createSharedFolder(testForm)');
  assert.equal(context.testForm.values.name,'Aufträge');
  assert.match(error.textContent,/bereits vorhanden/);
  assert.equal(run('shareBusy'),false);
});

test('multi-upload sends real multipart files with CSRF and never writes server metadata to browser storage', async () => {
  const {run,context,calls,stored,form}=setup();await run('loadSharedFiles()');
  context.files=[{name:'a.txt',size:5},{name:'a.txt',size:6}];context.testForm=form();
  await run('uploadSharedFiles(files,testForm)');
  const uploads=calls.filter(call=>call.options.method==='POST');
  assert.equal(uploads.length,2);
  assert.equal(uploads[0].options.body.values.file,context.files[0]);
  assert.equal(uploads[1].options.body.values.file,context.files[1]);
  assert.equal(uploads[0].options.headers['X-CSRFToken'],'test');
  assert.equal(uploads[0].options.headers['Content-Type'],undefined);
  assert.equal(context.testForm.resets,1);
  run("data.sharedFiles=[{name:'secret'}];data.sharedFolders=[{name:'secret'}];save('ok',undefined,false);");
  const saved=JSON.parse([...stored.values()][0]);
  assert.equal(saved.sharedFiles,undefined);assert.equal(saved.sharedFolders,undefined);
});

test('upload size errors and network failures retain selection and release controls', async () => {
  const {run,context,calls,error,form}=setup();await run('loadSharedFiles()');
  context.files=[{name:'too-large',size:50*1024*1024+1}];context.testForm=form();
  await run('uploadSharedFiles(files,testForm)');
  assert.equal(calls.length,1);
  assert.match(error.textContent,/Maximal/);
  context.files=[{name:'good.txt',size:1}];
  context.fetch=async()=>{throw new Error('Verbindung unterbrochen');};
  await run('uploadSharedFiles(files,testForm)');
  assert.match(error.textContent,/Verbindung unterbrochen/);
  assert.equal(context.testForm.resets,0);
  assert.equal(run('shareBusy'),false);
});

test('partial upload removes completed files from selection before retry', async () => {
  const {run,context,error,form,snapshot}=setup();await run('loadSharedFiles()');
  context.files=[{name:'first',size:1},{name:'second',size:1}];context.testForm=form();
  context.DataTransfer=class {constructor(){this.files=[];this.items={add:file=>this.files.push(file)};}};
  let count=0;
  context.fetch=async(_,options)=> options?.method==='POST' && ++count===2 ? {ok:false,status:503,json:async()=>({error:'Nicht verfügbar'})} : {ok:true,json:async()=>snapshot};
  await run('uploadSharedFiles(files,testForm)');
  assert.match(error.textContent,/1 von 2/);
  assert.equal(context.testForm.input.files.length,1);
  assert.equal(context.testForm.input.files[0].name,'second');
});

test('guest folders and files persist across role changes in a separate local library', async () => {
  const {run,context,form,stored,blobs}=setup(false);await run('loadSharedFiles()');
  context.testForm=form({name:'Übung'});await run('createSharedFolder(testForm)');
  const id=run('data.sharedFolders[0].id');
  await run(`loadSharedFiles(${JSON.stringify(id)})`);
  context.files=[{name:'test.txt',size:3}];context.testForm=form();
  await run('uploadSharedFiles(files,testForm)');
  assert.equal(blobs.size,1);
  run("view='kp';");await run('loadSharedFiles()');
  assert.equal(run('shareSnapshot.files.length'),1);
  assert.match(run('sharedFilesPage()'),/test.txt/);
  assert.ok(JSON.parse([...stored.values()][0]).sharedFiles.length);
});
