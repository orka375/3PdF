const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n');
const statusCode = source.slice(source.indexOf('let statusBusy ='), source.indexOf('function refreshStatusOverview()'));

function setup(serverMode = true) {
  const calls = [];
  const button = {disabled: false};
  const form = {querySelectorAll: () => [button]};
  const context = vm.createContext({serverMode, data: {statusReports: {Ambos: {stand: {task: 'Original'}, mbg: {MBG: '2'}, versions: {stand: 1, mbg: 3}}}},
    document: {cookie: 'csrftoken=csrf'}, content: {querySelector: () => null, querySelectorAll: () => []}, notice: {textContent: ''},
    save: (...args) => calls.push(args), refreshStatusOverview() {}, syncReportCollections() {}, reportTime: value => value,
    fetch: async (url, options) => {
      calls.push({url, options});
      return {ok: true, json: async () => ({unit: 'Ambos', chapter: 'stand', values: {task: 'Server'}, version: 2, updatedAt: '2026-11-28T12:00:00+00:00'})};
    },
  });
  vm.runInContext('function statusReport(unit) { return data.statusReports[unit] ?? {}; }\n' + statusCode, context);
  return {context, calls, form, button};
}

test('status save uses the chapter version, CSRF and confirmed server values', async () => {
  const {context, calls, form} = setup();
  assert.equal(await context.saveStatusReport('Ambos', {stand: {task: 'New'}}, 'Saved', undefined, form), true);
  const payload = JSON.parse(calls[0].options.body);
  assert.deepEqual(payload, {unit: 'Ambos', chapter: 'stand', values: {task: 'New'}, version: 1});
  assert.equal(calls[0].options.headers['X-CSRFToken'], 'csrf');
  assert.equal(context.data.statusReports.Ambos.stand.task, 'Server');
  assert.equal(context.data.statusReports.Ambos.versions.stand, 2);
  assert.equal(context.data.statusReports.Ambos.versions.mbg, 3);
  assert.equal(context.data.statusReports.Ambos.mbg.MBG, '2');
});

test('conflict preserves the loaded report and does not announce success', async () => {
  const {context, calls, form, button} = setup();
  context.fetch = async () => ({ok: false, status: 409, json: async () => ({error: 'Bitte neu laden.'})});
  assert.equal(await context.saveStatusReport('Ambos', {stand: {task: 'Stale'}}, 'Saved', undefined, form), false);
  assert.equal(context.data.statusReports.Ambos.stand.task, 'Original');
  assert.equal(context.data.statusReports.Ambos.versions.stand, 1);
  assert.equal(button.disabled, false);
  assert.equal(calls.length, 0);
  assert.match(context.notice.textContent, /Bitte neu laden/);
});

test('network error leaves the report unchanged and the form usable', async () => {
  const {context, form, button} = setup();
  context.fetch = async () => { throw new Error('Offline'); };
  assert.equal(await context.saveStatusReport('Ambos', {stand: {task: 'Unsaved'}}, 'Saved', undefined, form), false);
  assert.equal(context.data.statusReports.Ambos.stand.task, 'Original');
  assert.equal(button.disabled, false);
  assert.match(context.notice.textContent, /Eingaben wurden nicht gespeichert/);
});

test('a second submission cannot issue another write while a save is pending', async () => {
  const {context, form, button} = setup();
  let resolve;
  let requests = 0;
  context.fetch = () => { requests++; return new Promise(done => { resolve = done; }); };
  const first = context.saveStatusReport('Ambos', {stand: {task: 'First'}}, 'Saved', undefined, form);
  assert.equal(button.disabled, true);
  assert.equal(await context.saveStatusReport('Ambos', {stand: {task: 'Second'}}, 'Saved', undefined, form), false);
  resolve({ok: true, json: async () => ({values: {task: 'First'}, version: 2, updatedAt: '2026-11-28T12:00:00Z'})});
  assert.equal(await first, true);
  assert.equal(requests, 1);
});

test('local preview still saves without backend access', async () => {
  const {context, calls, form} = setup(false);
  context.fetch = () => { throw new Error('Unexpected backend call'); };
  assert.equal(await context.saveStatusReport('Ambos', {stand: {task: 'Local'}}, 'Saved', '2026-11-28T12:00:00Z', form), true);
  assert.equal(context.data.statusReports.Ambos.stand.task, 'Local');
  assert.equal(calls.length, 1);
});
