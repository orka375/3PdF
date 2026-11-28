const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n');
const peopleSource = source.slice(source.indexOf('async function savePeopleConfig('), source.indexOf('function featureRequests('));
const bootstrapSource = source.slice(source.indexOf('async function bootstrapMapSession('), source.indexOf('function render()'));
const own = {id: 'person-a', unit: 'Ambos', name: 'Original', rank: 'Wm', role: 'Grfhr', location: 'Bei Truppe', comment: '', version: 1};

function setup(serverMode = true) {
  const calls = [];
  const form = {isConnected: true, querySelectorAll: () => [{disabled: false}]};
  const context = vm.createContext({
    serverMode, data: {people: [{...own}], vehicles: []}, peopleBusy: false,
    editUnit: () => 'Ambos', personColumns: ['unit', 'rank', 'name', 'role', 'location', 'comment'].map(key => [key, key]),
    peopleConfigColumns: () => ['rank', 'name', 'role', 'assignment'].map(key => [key, key]),
    readConfigCsv: async () => [], preferences: () => ({locations: ['Bei Truppe']}),
    csvKey: value => value.trim().toLowerCase(), crypto: {randomUUID: () => 'new-id'},
    vehicleCrewKeys: [], vehicleCrewMember: () => undefined, personEditing: own.id,
    save: (...args) => calls.push(args), refreshPersonStatus() {}, refreshStatusOverview() {}, preserveBrowserPlanning() {},
    document: {cookie: 'csrftoken=test'}, notice: {textContent: ''},
    fetch: async (url, options) => { calls.push({url, options}); return {ok: true, json: async () => [{...own, name: 'Server', version: 2}]}; },
  });
  vm.runInContext(peopleSource, context);
  return {context, calls, form};
}

test('the complete application JavaScript parses', () => {
  assert.doesNotThrow(() => new vm.Script(source));
});

test('single edit waits for server and uses returned version and CSRF token', async () => {
  const {context, calls, form} = setup();
  await context.savePersonStatus(form, context.data.people[0], {name: 'Changed'});
  assert.equal(context.data.people[0].name, 'Server');
  assert.equal(context.data.people[0].version, 2);
  assert.equal(calls[0].url, '/api/people/');
  assert.equal(calls[0].options.headers['X-CSRFToken'], 'test');
  const body = JSON.parse(calls[0].options.body);
  assert.equal(body.changes[0].version, 1);
  assert.equal(body.changes[0].name, 'Changed');
  assert.equal(calls[1][0], 'Personenstatus gespeichert.');
});

test('failed save preserves data and editing state without success message', async () => {
  const {context, calls, form} = setup();
  context.fetch = async () => { throw new Error('Verbindung unterbrochen'); };
  await context.savePersonStatus(form, context.data.people[0], {name: 'Unsaved'});
  assert.equal(context.data.people[0].name, 'Original');
  assert.equal(context.personEditing, own.id);
  assert.equal(calls.length, 0);
  assert.match(context.notice.textContent, /Eingaben wurden nicht gespeichert/);
});

test('conflict keeps the roster unchanged and displays server error', async () => {
  const {context, form} = setup();
  context.fetch = async () => ({ok: false, status: 409, json: async () => ({error: 'Bitte neu laden.'})});
  assert.equal(await context.persistPeople(form, [{...own, name: 'Stale'}]), false);
  assert.equal(context.data.people[0].name, 'Original');
  assert.match(context.notice.textContent, /Bitte neu laden/);
});

test('roster save sends only changed people and preserves concurrent additions', async () => {
  const {context, calls, form} = setup();
  context.data.people.push({...own, id: 'unchanged', name: 'Unchanged'});
  const serverPeople = [{...own, name: 'Changed', version: 2}, {...own, id: 'parallel', name: 'Parallel'}];
  context.fetch = async (url, options) => {
    calls.push({url, options});
    return {ok: true, json: async () => serverPeople};
  };
  const fields = {get: () => null, getAll: () => []};
  const read = key => {
    for (const person of context.data.people) {
      const field = key.replace('roster-' + person.id + '-', '');
      if (field !== key) return person.id === own.id && field === 'name' ? 'Changed' : person[field];
    }
    return '';
  };
  await context.savePeopleConfig(form, fields, read);
  const payload = JSON.parse(calls[0].options.body);
  assert.equal(payload.changes.length, 1);
  assert.equal(payload.changes[0].id, own.id);
  assert.equal(context.data.people[1].id, 'parallel');
});

test('local prototype still edits without a server request', async () => {
  const {context, calls, form} = setup(false);
  context.fetch = () => { throw new Error('Unexpected request'); };
  await context.savePersonStatus(form, context.data.people[0], {name: 'Local'});
  assert.equal(context.data.people[0].name, 'Local');
  assert.equal(calls.length, 1);
});

test('CSV additions and explicit roster deletions use the same atomic request', async () => {
  const {context, calls, form} = setup();
  context.readConfigCsv = async () => [{name: 'CSV Person', zug: 'Ambos'}];
  await context.savePeopleConfig(form, {get: () => null, getAll: () => [own.id]}, () => '');
  const payload = JSON.parse(calls[0].options.body);
  assert.equal(payload.changes.length, 1);
  assert.equal(payload.changes[0].name, 'CSV Person');
  assert.equal(payload.changes[0].unit, 'Ambos');
  assert.equal(payload.changes[0].version, undefined);
  assert.deepEqual(payload.deletes, [{id: own.id, version: 1}]);
});

test('failed roster save does not remove people or their local vehicle assignments', async () => {
  const {context, calls, form} = setup();
  context.data.vehicles = [{unit: 'Ambos', driver: own.id}];
  context.vehicleCrewKeys = ['driver'];
  context.vehicleCrewMember = people => people[0];
  context.fetch = async () => { throw new Error('Offline'); };
  await context.savePeopleConfig(form, {get: () => null, getAll: () => [own.id]}, () => '');
  assert.equal(context.data.people.length, 1);
  assert.equal(context.data.vehicles[0].driver, own.id);
  assert.equal(calls.length, 0);
});

test('startup failure never falls back to browser sample people', async () => {
  const {context} = setup();
  context.content = {textContent: ''};
  context.fetch = async () => { throw new Error('Offline'); };
  vm.runInContext(bootstrapSource, context);
  await context.bootstrapMapSession();
  assert.equal(context.data.people.length, 0);
  assert.match(context.content.textContent, /konnte nicht geladen werden/);
});
