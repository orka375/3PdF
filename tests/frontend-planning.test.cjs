const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n')
  .replace('bootstrapMapSession();', '');
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup(stored = new Map()) {
  const handlers = {};
  const content = {querySelector: () => null, querySelectorAll: () => [],
    addEventListener: (event, fn) => (handlers[event] ??= []).push(fn)};
  const context = vm.createContext({
    structuredClone, Intl, Date, URL, URLSearchParams, console,
    crypto: require('node:crypto').webcrypto,
    document: {querySelector: key => key === '#map-symbol-catalog' ? {textContent:catalogue} : content,
      querySelectorAll: () => [], documentElement: {hasAttribute: () => false}},
    localStorage: {getItem: key => stored.get(key), setItem: (key, value) => stored.set(key, value)},
    FormData: class {
      constructor(form) { this.values = form.values; }
      get(key) { return this.values[key] ?? null; }
      getAll(key) { return key in this.values ? [].concat(this.values[key]) : []; }
      has(key) { return key in this.values; }
    },
  });
  vm.runInContext(source, context);
  vm.runInContext('render = () => {};', context);
  const run = code => vm.runInContext(code, context);
  function submit(attribute, values, dataset = {}) {
    const form = {values, dataset, hasAttribute:key => key === attribute,
      querySelector: () => ({textContent:''})};
    return Promise.all(handlers.submit.map(handler => handler({target:form, preventDefault(){}})));
  }
  return {context, run, submit, stored};
}

test('ToDo assignment, filtering, edit, completion and persistence feed the same matrix entry', () => {
  const {run, submit, stored} = setup();
  run("view = 'kp'; data.todos = [];");
  const values = {title:'KpRap vorbereiten', priority:'A', assignee:'Alle Z', date:'2026-11-28', time:'08:00', timePreset:'KpRap'};
  submit('data-todo', values);
  assert.equal(run('data.todos.length'), 1);
  assert.equal(run('data.todos[0].createdBy'), 'Kp Kdt');
  assert.equal(run('todoMatrixEntries().length'), 4);
  run("view = 'zug'; previewUnit = 'Bivio'; todoFilters.unit = 'Bivio';");
  assert.equal(run('filteredTasks().length'), 1);
  assert.equal(run('todoMatrixEntries().filter(entry => visibleEntry(entry, false)).length'), 1);
  const taskId = run('data.todos[0].id');
  run("view = 'kp';");
  submit('data-todo', {...values, title:'Neuer Titel', time:'09:00'}, {taskId});
  assert.equal(run('todoMatrixEntries()[0].title'), 'Neuer Titel');
  assert.equal(run('todoMatrixEntries()[0].start'), '09:00');
  assert.equal(run('data.entries.some(entry => entry.todoId)'), false);
  run("data.todos[0].done = true; todoFilters.state = 'Offen';");
  assert.equal(run('filteredTasks().length'), 0);
  assert.equal(run('todoMatrixEntries()[0].missionState'), 'Abgeschlossen');
  run("save('Test');");
  const reloaded = setup(stored);
  assert.equal(reloaded.run('data.todos[0].done'), true);
  assert.equal(reloaded.run('todoMatrixEntries()[0].start'), '09:00');
});

test('incomplete and invalid ToDo dates do not create tasks', () => {
  const {run, submit} = setup();
  run('data.todos = [];');
  const values = {title:'Test', priority:'A', assignee:'Ambos', time:'08:00'};
  submit('data-todo', values);
  submit('data-todo', {...values, date:'2026-02-30'});
  assert.equal(run('data.todos.length'), 0);
});

test('late ToDos span midnight and retain a full 30 minute duration', () => {
  const {run} = setup();
  run("data.todos = [{id:'late', title:'Spät', assignee:'Ambos', date:'2026-11-28', time:'23:50'}];");
  assert.equal(run('todoMatrixEntries()[0].endDate'), '2026-11-29');
  assert.equal(run('todoMatrixEntries()[0].end'), '00:20');
  assert.equal(run('matrixEntryTimes(todoMatrixEntries()[0]).end - matrixEntryTimes(todoMatrixEntries()[0]).start'), 30);
  assert.equal(run('canEditEntry(todoMatrixEntries()[0])'), false);
});

test('Führung is visible to every Z; editing, lane changes and copying into Führung require KpKdt', () => {
  const {run} = setup();
  run("data.entries = [{id:'f', category:'Führung', block:'Züge', unit:'Canale', createdBy:'Canale', title:'Führung', start:'08:00', end:'09:00'}];");
  assert.equal(run('visibleEntry(data.entries[0], false)'), true);
  assert.equal(run('canEditEntry(data.entries[0])'), false);
  assert.equal(run("matrixTrackWritable({category:'Führung', unit:'Ambos'})"), false);
  assert.equal(run("canRenameMatrixLane('Ambos', 'Führung')"), false);
  const count = run('data.entries.length');
  run("duplicateMatrixEntry(data.entries[0], matrixEntryTimes(data.entries[0])); addMatrixLane('Führung');");
  assert.equal(run('data.entries.length'), count);
  run("view = 'kp';");
  assert.equal(run('canEditEntry(data.entries[0])'), true);
  assert.equal(run("matrixTrackWritable({category:'Führung', unit:'Ambos'})"), true);
});

test('Zfhr sees all additional Führung lanes including empty lanes', () => {
  const {run} = setup();
  run("data.matrixCategoryLanes['Führung|Canale|extra'] = [{id:'canale-extra', title:'Canale Führung'}];");
  assert.match(run('matrixTimeline(false)'), /Canale Führung/);
  assert.doesNotMatch(run('matrixTimeline(false)').split('data-category="Führung"')[1].split('</section>')[0], /data-add-matrix-line|data-matrix-add-block|data-matrix-lane-name/);
});

test('roster configuration hides status fields while retaining assignment', () => {
  const {run} = setup();
  assert.match(run('peopleConfig()'), /Einteilung/);
  assert.doesNotMatch(run('peopleConfig()'), /roster-[^" ]+-(location|comment)/);
  assert.match(run("entryForm(null, 'Züge', '2026-11-28', 'Andere')"), /name="owner" required/);
  assert.match(run("missionForm(null, '2026-11-28')"), /name="customResponsible"/);
});

test('saving roster configuration preserves hidden location and comment fields', async () => {
  const {run, context} = setup();
  run("data.people = [{id:'p', unit:'Ambos', rank:'Sdt', name:'Test', role:'Aufkl', assignment:'', location:'Urlaub', comment:'Beibehalten'}];");
  const values = {'roster-p-rank':'Sdt', 'roster-p-name':'Test', 'roster-p-role':'Aufkl', 'roster-p-assignment':'Patr 34'};
  const form = {isConnected:true};
  await context.savePeopleConfig(form, {get: () => null, getAll: () => []}, key => values[key] || '');
  assert.equal(run('data.people[0].assignment'), 'Patr 34');
  assert.equal(run('data.people[0].location'), 'Urlaub');
  assert.equal(run('data.people[0].comment'), 'Beibehalten');
});

test('company settings validate, persist and supply custom statuses and time presets to a Z', async () => {
  const {run, submit, stored} = setup();
  run("view = 'kp';");
  const values = {locations:'Bei Truppe', assignees:'Kp Kdt\nAmbos', vehicleWarningThreshold:'30',
    missionOwners:'Kp Kdt | Kp Kdt', statusOptions:'Bei Truppe | green\nSpezialeinsatz | yellow',
    staleWarningEnabled:'on', staleWarningMinutes:'60', 'preset-KpRap':'07:30', 'preset-Abend':'18:00', 'preset-AV':'20:00'};
  await submit('data-config', values);
  assert.equal(run('companyConfig().staleWarningEnabled'), true);
  assert.equal(run('companyConfig().staleWarningMinutes'), 60);
  assert.equal(run('companyConfig().todoTimes.KpRap'), '07:30');
  run("view = 'zug'; previewUnit = 'Bivio';");
  assert.equal(run("preferences().locations.includes('Spezialeinsatz')"), true);
  const reloaded = setup(stored);
  assert.equal(reloaded.run('companyConfig().todoTimes.KpRap'), '07:30');
  run("view = 'kp';");
  await submit('data-config', {...values, statusOptions:'Fehler | purple'});
  assert.equal(run('companyConfig().statusOptions[1].name'), 'Spezialeinsatz');
});

test('Z cannot change Kp settings or edit another Z task', () => {
  const {run, submit} = setup();
  const before = run('JSON.stringify(companyConfig())');
  submit('data-config', {locations:'Bei Truppe', assignees:'Ambos', vehicleWarningThreshold:'30',
    missionOwners:'Ambos | Ambos', statusOptions:'Manipuliert | red', staleWarningMinutes:'1'});
  assert.equal(run('JSON.stringify(companyConfig())'), before);
  run("data.todos = [{id:'foreign', title:'Original', createdBy:'Bivio', assignee:'Bivio', priority:'B'}];");
  submit('data-todo', {title:'Geändert', priority:'A', assignee:'Ambos'}, {taskId:'foreign'});
  assert.equal(run('data.todos[0].title'), 'Original');
});
