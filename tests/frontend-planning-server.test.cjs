const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n').replace('bootstrapMapSession();', '');
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup() {
  const handlers = {}, stored = new Map(), calls = [];
  const content = {querySelector: () => null, querySelectorAll: () => [], addEventListener: (event, fn) => (handlers[event] ??= []).push(fn)};
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, console,
    crypto: require('node:crypto').webcrypto,
    document: {cookie:'csrftoken=test', querySelector: key => key === '#map-symbol-catalog' ? {textContent:catalogue} : content,
      querySelectorAll: () => [], documentElement: {hasAttribute: () => true}},
    localStorage: {getItem:key => stored.get(key), setItem:(key, value) => stored.set(key, value)},
    fetch: async (url, options) => {
      const body = JSON.parse(options.body);
      calls.push(body);
      return {ok:true, json:async () => body.kind === 'layout' ? {...body, version:body.version+1} :
        body.action === 'delete' ? {id:body.id, deleted:true} :
          {...body.values, id:body.id, version:body.version+1, createdBy:'Kp Kdt', createdAt:'2026-11-28T12:00:00Z'}};
    },
    FormData: class {
      constructor(form) { this.values = form?.values ?? {}; }
      get(key) { return this.values[key] ?? null; }
      getAll(key) { return key in this.values ? [].concat(this.values[key]) : []; }
      has(key) { return key in this.values; }
      append(key, value) { this.values[key] = value; }
    },
  });
  vm.runInContext(source, context);
  const run = code => vm.runInContext(code, context);
  run("render = () => {}; view = 'kp'; data.todos = []; data.entries = []; data.matrixLanes = {}; data.matrixCategoryLanes = {}; data.matrixLaneNames = {};");
  async function submit(attribute, values, dataset = {}) {
    const error = {textContent:''};
    const form = {values, dataset, isConnected:true, hasAttribute:key => key === attribute,
      querySelector: () => error, querySelectorAll: () => []};
    await Promise.all(handlers.submit.map(handler => handler({target:form, preventDefault(){}})));
    return error;
  }
  return {context, calls, stored, run, submit};
}

const todo = {title:'Shared task', priority:'A', assignee:'Alle Z', date:'2026-11-28', time:'08:00', timePreset:'KpRap'};

test('task saves use server metadata and produce four derived matrix blocks without duplicate storage', async () => {
  const {calls, run, submit, stored} = setup();
  await submit('data-todo', todo);
  assert.equal(calls[0].kind, 'todo');
  assert.equal(calls[0].version, 0);
  assert.equal(run('data.todos[0].version'), 1);
  assert.equal(run('data.todos[0].createdBy'), 'Kp Kdt');
  assert.equal(run('todoMatrixEntries().length'), 4);
  assert.equal(run('data.entries.length'), 0);
  const cached = JSON.parse([...stored.values()][0]);
  for (const key of ['todos', 'entries', 'matrixLanes', 'matrixCategoryLanes', 'matrixLaneNames']) assert.equal(key in cached, false);
});

test('task conflicts preserve the loaded task and editing state', async () => {
  const {context, run, submit} = setup();
  run("data.todos = [{id:'task',version:1,createdBy:'Kp Kdt',title:'Original',assignee:'Alle Z',done:false}]; todoEditing='task';");
  context.fetch = async () => ({ok:false, status:409, json:async () => ({error:'Bitte neu laden.'})});
  await submit('data-todo', {...todo, title:'Unsaved'}, {taskId:'task'});
  assert.equal(run('data.todos[0].title'), 'Original');
  assert.equal(run('todoEditing'), 'task');
  assert.match(run('notice.textContent'), /Bitte neu laden/);
});

test('time block forms save before local state changes', async () => {
  const {run, submit, calls} = setup();
  await submit('data-entry', {title:'Shared block', date:'2026-11-28', start:'10:00', end:'11:00',
    owner:'Kp Kdt', category:'Führung', entryState:'Geplant'}, {block:'Allgemein', entry:''});
  assert.equal(calls[0].kind, 'entry');
  assert.equal(run('data.entries[0].version'), 1);
  assert.equal(run('data.entries[0].title'), 'Shared block');
});

test('duplicate sends a new id and version zero, retaining shared attachment references', async () => {
  const {run, calls} = setup();
  run("data.entries = [{id:'original',version:7,kind:'zeitblock',title:'Copy',category:'Führung',block:'Allgemein',unit:'',date:'2026-11-28',start:'10:00',end:'11:00',createdBy:'Kp Kdt',attachments:[{id:'file',name:'test.txt'}]}];");
  await run('duplicateMatrixEntry(data.entries[0], matrixMoveRange(data.entries[0], matrixDayStart("2026-11-28") + 720))');
  assert.equal(calls[0].version, 0);
  assert.notEqual(calls[0].id, 'original');
  assert.equal(calls[0].values.attachments[0].id, 'file');
  assert.equal(run('data.entries.length'), 2);
  assert.equal(run('data.entries[0].version'), 7);
});

test('drag conflict leaves the original time and lane unchanged', async () => {
  const {run, context} = setup();
  run("data.entries = [{id:'entry',version:1,kind:'zeitblock',title:'Original',category:'BLAU',block:'Züge',unit:'Ambos',date:'2026-11-28',start:'10:00',end:'11:00',createdBy:'Kp Kdt'}];");
  run("matrixDrag = {id:1,moved:true,entry:data.entries[0],button:{style:{}},left:'1%',width:'1%',origin:{category:'BLAU',lane:''},target:undefined,next:matrixMoveRange(data.entries[0],matrixDayStart('2026-11-28')+720),range:matrixEntryTimes(data.entries[0])};");
  context.performance = {now: () => 0};
  context.fetch = async () => ({ok:false, status:409, json:async () => ({error:'Conflict'})});
  await run("finishMatrixDrag({pointerId:1,type:'pointerup'})");
  assert.equal(run('data.entries[0].start'), '10:00');
  assert.equal(run('data.entries[0].version'), 1);
});

test('lane changes persist their scoped version and reload from the server snapshot', async () => {
  const {run, calls} = setup();
  await run("addMatrixLane('Führung')");
  assert.equal(calls[0].kind, 'layout');
  assert.equal(run("layoutVersions['Führung|Kp Kdt']"), 1);
  assert.equal(run("categoryMatrixLanes('Führung','Kp Kdt').length"), 1);
  run("applyPlanningSnapshot({todos:[],entries:[],layouts:[{category:'Führung',unit:'Kp Kdt',version:3,lanes:[{id:'extra',title:'Shared'}],names:{extra:'Named'}}]})");
  assert.equal(run("matrixLaneTitle('Führung','Kp Kdt','extra')"), 'Named');
  assert.equal(run("layoutVersions['Führung|Kp Kdt']"), 3);
});

test('loading a server snapshot removes demo and old browser planning', () => {
  const {run} = setup();
  run("data.todos=[{id:'old'}];data.entries=[{id:'old'}]; data.matrixLaneNames={'Andere|Ambos|old':'Old'};applyPlanningSnapshot({todos:[],entries:[],layouts:[]});");
  assert.equal(run('data.todos.length + data.entries.length + Object.keys(data.matrixLaneNames).length'), 0);
});

test('old browser planning is backed up once before server data replaces it', () => {
  const {run, stored} = setup();
  stored.set('3pdf-oberflaechenentwurf-v2', JSON.stringify({todos:[{id:'old'}], entries:[{id:'old-entry'}]}));
  run('preserveBrowserPlanning(); applyPlanningSnapshot({todos:[],entries:[],layouts:[]}); save("Saved"); preserveBrowserPlanning();');
  const backup = JSON.parse(stored.get('3pdf-oberflaechenentwurf-v2-planning-backup'));
  assert.equal(backup.todos[0].id, 'old');
  assert.equal(backup.entries[0].id, 'old-entry');
  assert.equal('todos' in JSON.parse(stored.get('3pdf-oberflaechenentwurf-v2')), false);
});
