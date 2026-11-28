const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n').replace('bootstrapMapSession();', '');
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup() {
  const handlers = {}, stored = new Map();
  const content = {querySelector: () => null, querySelectorAll: () => [], addEventListener: (event, fn) => (handlers[event] ??= []).push(fn)};
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, TextEncoder, console,
    crypto: require('node:crypto').webcrypto,
    document: {querySelector: key => key === '#map-symbol-catalog' ? {textContent:catalogue} : content,
      querySelectorAll: () => [], documentElement: {hasAttribute: () => false}},
    localStorage:{getItem:key => stored.get(key), setItem:(key, value) => stored.set(key, value)},
    FormData:class {
      constructor(form) { this.values = form.values; }
      get(key) { return this.values[key] ?? null; }
      getAll(key) { return key in this.values ? [].concat(this.values[key]) : []; }
      has(key) { return key in this.values; }
    }
  });
  vm.runInContext(source, context);
  vm.runInContext('render = () => {};', context);
  const run = code => vm.runInContext(code, context);
  async function submit(attribute, values, dataset = {}) {
    const form = {values, dataset, isConnected:false, hasAttribute:key => key === attribute,
      querySelector: () => ({textContent:''}), querySelectorAll: () => []};
    await Promise.all(handlers.submit.map(handler => handler({target:form, preventDefault(){}})));
  }
  return {run, context, submit, stored, handlers};
}

test('person filters combine unit, assignment, reality/exercise status and query', () => {
  const {run} = setup();
  run("view='kp'; data.people=[{id:'a', unit:'Ambos', name:'Muster', rank:'Wm', assignment:'Patr 12', location:'Bei Truppe', exerciseLocation:'Urlaub'}, {id:'b', unit:'Bivio', name:'Andere', assignment:'ZTrupp', location:'Urlaub'}]; personFilters={unit:'Ambos', assignment:'Patr 12', status:'Urlaub', query:'muster'};");
  assert.equal(run('filteredPeople(true).length'), 1);
  assert.match(run("personLocation('Urlaub')"), /data-light="yellow"/);
  assert.match(run('personStatus(true)'), /Status Realität/);
  assert.match(run('personStatus(true)'), /Status U/);
  run("data.companyConfig.statusOptions.push({name:'Eigener Status',color:'red'});");
  assert.match(run("personLocation('Eigener Status')"), /data-light="red"/);
  run("view='zug'; previewUnit='Bivio'; personFilters={unit:'Ambos',assignment:'',status:'',query:''};");
  assert.equal(run('filteredPeople(false)[0].id'), 'b');
});

test('all stock types compute availability and reject invalid combined losses', async () => {
  const {run, submit} = setup();
  const values = {'Schlüsselsysteme:MG 7.5 mm:Bestand':'10', 'Schlüsselsysteme:MG 7.5 mm:Defekt':'2',
    'Schlüsselsysteme:MG 7.5 mm:In Reparatur':'1', 'new-row-Schlüsselsysteme':'Neues Gerät'};
  await submit('data-report-counts', values, {reportCounts:'equipment'});
  assert.equal(run("reportCount(statusReport('Ambos').equipment, reportTables.equipment[0], 'MG 7.5 mm', 'Verfügbar')"), 7);
  assert.equal(run("statusReport('Ambos').equipment._rows.Schlüsselsysteme[0]"), 'Neues Gerät');
  assert.match(run("reportCounts('equipment', statusReport('Ambos'), true)"), /Neues Gerät/);
  assert.doesNotMatch(run("reportCounts('equipment', statusReport('Ambos'), true)"), /name="[^"]*:Verfügbar"/);
  await submit('data-report-counts', {...values, 'Schlüsselsysteme:MG 7.5 mm:Defekt':'8', 'Schlüsselsysteme:MG 7.5 mm:Zerstört':'4', 'new-row-Schlüsselsysteme':''}, {reportCounts:'equipment'});
  assert.equal(run("statusReport('Ambos').equipment['Schlüsselsysteme:MG 7.5 mm:Defekt']"), 2);
  assert.equal(run("reportCount({'Schlüsselgüter:Batterien RLV:Total':12.5,'Schlüsselgüter:Batterien RLV:Verbraucht':2.5}, reportTables.goods[0], 'Batterien RLV', 'Verfügbar')"), 10);
});

test('company sums include custom systems across units without counting stored availability twice', () => {
  const {run} = setup();
  run("data.statusReports={Ambos:{equipment:{_rows:{Schlüsselsysteme:['Custom']},'Schlüsselsysteme:Custom:Bestand':10,'Schlüsselsysteme:Custom:Defekt':2,'Schlüsselsysteme:Custom:Verfügbar':99}},Bivio:{equipment:{_rows:{Schlüsselsysteme:['Custom']},'Schlüsselsysteme:Custom:Bestand':5,'Schlüsselsysteme:Custom:Zerstört':1}}};");
  assert.equal(run("aggregateReport('equipment').equipment['Schlüsselsysteme:Custom:Bestand']"), 15);
  assert.equal(run("reportCount(aggregateReport('equipment').equipment, reportTables.equipment[0], 'Custom', 'Verfügbar')"), 12);
  assert.equal(run("reportGroups('equipment', aggregateReport('equipment'))[0].rows.filter(row=>row==='Custom').length"), 1);
  assert.match(run("companyInventory(['equipment'])"), /Custom/);
  run("data.vehicles=[{type:'Eagle',state:'Verfügbar'}, {type:'Eagle',state:'Defekt'}];");
  assert.match(run('fleetSummary()'), /<th>Eagle<\/th><td>2<\/td><td>1<\/td><td>1<\/td>/);
});

test('stale warning respects switch, exact duration and absent timestamps', () => {
  const {run} = setup();
  run('data.companyConfig.staleWarningEnabled = true; data.companyConfig.staleWarningMinutes = 30;');
  assert.doesNotMatch(run("staleWarning('2026-11-28T10:00:00Z', Date.parse('2026-11-28T10:29:59Z'))"), /class="stale-warning"/);
  assert.match(run("staleWarning('2026-11-28T10:00:00Z', Date.parse('2026-11-28T10:30:00Z'))"), /Meldung veraltet/);
  assert.match(run("staleWarning(undefined)"), /Noch keine Meldung/);
  run('data.companyConfig.staleWarningEnabled = false;');
  assert.doesNotMatch(run('staleWarning(undefined)'), /class="stale-warning"/);
});

test('training checkboxes save and reopen results; foreign people cannot be edited', async () => {
  const {run, context} = setup();
  const field = {dataset:{student:'a',lessonCheck:'0'}, checked:true, hasAttribute:key=>key==='data-lesson-check'};
  await context.updateLesson(field);
  assert.equal(run("lessonResult(data.people.find(person=>person.id==='a'), {id:'0'})"), 'Absolviert');
  assert.match(run('training(false)'), /data-lesson-check="0"[^>]* checked/);
  field.checked = false;
  await context.updateLesson(field);
  assert.equal(run("data.lessonResults.a['0']"), 'Offen');
  field.dataset.student = 'c';
  await context.updateLesson({...field, checked:true});
  assert.equal(run("data.lessonResults.c?.['0']"), undefined);
});

test('CSV exports only filtered people/lessons and escapes formulas, quotes and newlines', () => {
  const {run} = setup();
  run("data.people=[{id:'a',unit:'Ambos',rank:'Wm',name:'=SUM(1;2)',assignment:'Patr 12'}, {id:'b',unit:'Ambos',name:'Andere'}]; data.lessonCatalog=[{id:'0',title:'Test; mit \"Zitat\"\\nZeile',active:true}]; data.lessonResults.a={'0':'Absolviert'}; trainingPersonFilter='a';");
  const csv = run('trainingCsv()');
  assert.equal(csv.charCodeAt(0), 0xfeff);
  assert.match(csv, /"'=SUM\(1;2\)"/);
  assert.match(csv, /"Test; mit ""Zitat""\nZeile"/);
  assert.match(csv, /Absolviert/);
  assert.doesNotMatch(csv, /Andere/);
});

test('Excel export is a valid OOXML ZIP containing the filtered matrix', () => {
  const {run} = setup();
  run("trainingPersonFilter='a'; data.lessonResults.a={'0':'Absolviert'}; data.people[0].name='Müller & <Test>'; ");
  const bytes = Buffer.from(run('trainingXlsx()'));
  const result = spawnSync('python', ['-c', [
    'import sys,io,zipfile,xml.etree.ElementTree as E',
    'z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read()))',
    'assert z.testzip() is None',
    '[E.fromstring(z.read(name)) for name in z.namelist()]',
    'root=E.fromstring(z.read("xl/worksheets/sheet1.xml"))',
    'ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}',
    'rows=root.findall("s:sheetData/s:row",ns)',
    'assert len(rows)==2',
    'values=[cell.find("s:is/s:t",ns).text for cell in rows[1]]',
    'assert values[2]=="Müller & <Test>"',
    'assert values[4]=="Absolviert"',
    'assert root.find("s:autoFilter",ns) is not None',
    'print("OOXML validated")',
  ].join('\n')], {input:bytes, encoding:'utf8', cwd:root});
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /OOXML validated/);
});

test('local preview counts one vote per role and supports retracting it', async () => {
  const {run, context} = setup();
  run("data.requests=[{id:'r',title:'Test',description:'Text',author:'Ambos',state:'Offen'}];");
  await context.voteRequest('r');
  assert.equal(run('requestVoteCount(data.requests[0])'), 1);
  assert.equal(run('requestVoted(data.requests[0])'), true);
  run("view='kp';");
  await context.voteRequest('r');
  assert.equal(run('requestVoteCount(data.requests[0])'), 2);
  await context.voteRequest('r');
  assert.equal(run('requestVoteCount(data.requests[0])'), 1);
  assert.match(run('featureRequests()'), /1 Stimmen/);
});
