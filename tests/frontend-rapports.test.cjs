const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = require('./app-source.cjs')(html);
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];

function setup(server = false) {
  const handlers = {}, stored = new Map();
  const content = {querySelector: () => null, querySelectorAll: () => [], addEventListener: (name, fn) => (handlers[name] ??= []).push(fn)};
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, console,
    crypto: require('node:crypto').webcrypto,
    document: {addEventListener(){}, cookie:'csrftoken=test', querySelector:key => key === '#map-symbol-catalog' ? {textContent:catalogue} : key === '.views' ? {addEventListener(){}} : content,
      querySelectorAll:() => [], documentElement:{getAttribute:() => null, hasAttribute:() => server}},
    localStorage:{getItem:key => stored.get(key), setItem:(key,value) => stored.set(key,value)},
    FormData:class { constructor(form) {this.values = form.values;} get(key) {return this.values[key] ?? null;} }
  });
  vm.runInContext(source, context);
  const run = code => vm.runInContext(code, context);
  run("render=()=>{}; view='kp'; data.rapports=[]; data.rapportPoints={}; data.todos=[];");
  async function submit(attribute, values, dataset = {}) {
    const error = {textContent:''};
    const form = {values, dataset, error, hasAttribute:key => key === attribute, querySelectorAll:() => [], querySelector:() => error};
    await Promise.all(handlers.submit.map(fn => fn({target:form, preventDefault(){}})));
    return form;
  }
  async function click(dataset, attributes = []) {
    const button = {dataset, hasAttribute:key => attributes.includes(key)};
    await Promise.all(handlers.click.map(fn => fn({target:{matches:() => false, closest:() => button}})));
  }
  return {context, run, submit, click, stored, content, handlers};
}

test('overview sorts by chosen date and escapes titles', () => {
  const {run} = setup();
  run(`data.rapports=[{id:'a',title:'Alt',date:'2026-12-01',template:'kprap'},
    {id:'b',title:'<script>alert(1)</script>',date:'2026-12-31',template:'kprap'},
    {id:'c',title:'Mitte',date:'2026-12-11',template:'kprap'}];`);
  assert.equal(run("sortedRapports().map(row=>row.id).join(',')"), 'b,c,a');
  const page = run('rapportsPage()');
  assert.match(page, /31\.12\.2026/);
  assert.match(page, /&lt;script&gt;/);
  assert.ok(page.indexOf('data-rapport-open="b"') < page.indexOf('data-rapport-open="c"'));
  run("view='zug';previewUnit='Ambos';");
  assert.doesNotMatch(run('rapportsPage()'), /data-rapport-create/);
});

test('creating and filling rapports stores each bullet and derives a real linked task', async () => {
  const {run, submit, click, stored} = setup();
  await submit('data-rapport-create', {title:'Abschluss', date:'2026-12-31', template:'kprap'});
  assert.equal(run('data.rapports.length'), 1);
  assert.equal(run('rapportSelected'), run('data.rapports[0].id'));
  await submit('data-rapport-add', {text:'• Material prüfen'}, {rapportTopic:'Allgemeines'});
  const pointId = run('data.rapportPoints[rapportSelected][0].id');
  assert.equal(run('data.rapportPoints[rapportSelected][0].text'), 'Material prüfen');
  await click({rapportTodo:pointId});
  assert.equal(run('data.todos.length'), 1);
  assert.equal(run('data.todos[0].title'), 'Material prüfen');
  assert.equal(run('data.todos[0].assignee'), 'Kp Kdt');
  assert.equal(run('data.todos[0].createdBy'), 'Kp Kdt');
  assert.equal(run('data.rapportPoints[rapportSelected][0].todoId'), run('data.todos[0].id'));
  await click({rapportTodo:pointId});
  assert.equal(run('data.todos.length'), 1);
  assert.match(run('rapportsPage()'), /ToDo öffnen/);
  await submit('data-rapport-point', {text:'Text korrigiert'}, {rapportPoint:pointId});
  assert.equal(run('data.rapportPoints[rapportSelected][0].text'), 'Text korrigiert');
  assert.equal(run('data.todos[0].title'), 'Material prüfen');
  assert.equal(JSON.parse([...stored.values()][0]).rapports.length, 1);
  run("rapportSection='d2';");
  assert.match(run('rapportsPage()'), /02\.01\.2027/);
});

test('all five role views have their own template-specific lists', () => {
  const {run} = setup();
  run("data.rapports=[{id:'r',title:'Rapport',date:'2026-12-11',template:'kprap'}];rapportSelected='r';data.rapportPoints.r=[];");
  for (const actor of ['Kp Kdt','Kdo Z','Ambos','Bivio','Canale']) {
    run(`view=${JSON.stringify(actor === 'Kp Kdt' ? 'kp' : 'zug')};previewUnit=${JSON.stringify(actor)};`);
    for (const section of ['review','d2','d1','varia']) {
      run(`rapportSection=${JSON.stringify(section)};`);
      const output = run('rapportsPage()');
      const expected = section === 'review' ? (actor === 'Kp Kdt' ? 1 : 4) : section === 'd2' && ['Kp Kdt','Kdo Z'].includes(actor) ? 4 : 1;
      assert.equal((output.match(/data-rapport-add /g) || []).length, expected, actor+'/'+section);
      assert.match(output, /<table/);
      assert.match(output, /Stichpunkte/);
      assert.match(output, /Aktion/);
    }
  }
});

test('server mutations await the response, use CSRF and do not cache rapport data', async () => {
  const {context, run, submit, stored} = setup(true);
  let calls = [];
  context.fetch = async (url, options) => {
    const body = JSON.parse(options.body); calls.push({url,options,body});
    return {ok:true, json:async () => ({report:{...body,createdAt:'2026-12-11T12:00:00Z'},points:[]})};
  };
  await submit('data-rapport-create', {title:'Gemeinsam',date:'2026-12-11',template:'kprap'});
  assert.equal(calls[0].url, '/api/rapports/');
  assert.equal(calls[0].options.headers['X-CSRFToken'], 'test');
  assert.equal(run('data.rapports[0].title'), 'Gemeinsam');
  const cache = JSON.parse([...stored.values()][0]);
  assert.equal('rapports' in cache, false);
  assert.equal('rapportPoints' in cache, false);
  context.fetch = async () => ({ok:false,status:409,json:async()=>({error:'Bitte neu laden.'})});
  await submit('data-rapport-add', {text:'Noch nicht gespeichert'}, {rapportTopic:'Allgemeines'});
  assert.equal(run('data.rapportPoints[rapportSelected].length'), 0);
  assert.match(run('notice.textContent'), /Eingaben bleiben erhalten/);
});

test('detail failures show a retryable error and never fall back to local samples', async () => {
  const {context, run} = setup(true);
  run("data.rapports=[{id:'r',title:'Rapport',date:'2026-12-11',template:'kprap'}];");
  context.fetch = async () => ({ok:false,status:503,json:async()=>({error:'Nicht verfügbar'})});
  await run("openRapport('r')");
  assert.match(run('rapportsPage()'), /role="alert"/);
  assert.match(run('rapportsPage()'), /Nicht verfügbar/);
  assert.doesNotMatch(run('rapportsPage()'), /data-rapport-add/);
  context.fetch = async () => ({ok:true,json:async()=>({report:{id:'r',title:'Aktuell',date:'2026-12-11',template:'kprap'},points:[]})});
  await run("openRapport('r')");
  assert.match(run('rapportsPage()'), /Aktuell/);
  assert.match(run('rapportsPage()'), /data-rapport-add/);
});

function seedPresentation(run) {
  run(`section='rapports';rapportSelected='r';rapportPresenting=true;
    data.rapports=[{id:'r',title:'Wochenrapport',date:'2026-12-11',template:'kprap'}];
    data.rapportPoints.r=[
      {id:'b-p',owner:'Bivio',section:'review',topic:'Personelles',text:'Bivio Personelles',version:1},
      {id:'a-p1',owner:'Ambos',section:'review',topic:'Personelles',text:'Ambos Punkt eins',version:1},
      {id:'a-a',owner:'Ambos',section:'review',topic:'Ausbildung',text:'Ambos Ausbildung',version:1},
      {id:'a-p2',owner:'Ambos',section:'review',topic:'Personelles',text:'Ambos Punkt zwei',version:1},
      {id:'kp-r',owner:'Kp Kdt',section:'review',topic:'Allgemeines',text:'Kp Rückblick',version:1}];`);
}

test('presentation groups every unit by topic and retains all empty contributions in agenda order', () => {
  const {run} = setup(); seedPresentation(run);
  assert.equal(run('rapportSlides().length'), 38);
  assert.equal(run("rapportSlides().slice(0,5).map(s=>s.owner).join(',')"), 'Kp Kdt,Kdo Z,Ambos,Bivio,Canale');
  assert.equal(run("rapportSlides()[2].points.map(p=>p.id).join(',')"), 'a-p1,a-p2');
  run('rapportSlideIndex=2;');
  const slide = run('rapportsPage()');
  assert.match(slide, /Ambos Punkt eins/);
  assert.match(slide, /Ambos Punkt zwei/);
  assert.doesNotMatch(slide, /Bivio Personelles/);
  assert.match(slide, /1\. Rückblick \/ Personelles \/ Ambos/);
  assert.match(slide, /Beitrag 3 von 38/);
  run('rapportSlideIndex=1;');
  assert.match(run('rapportsPage()'), /Keine Stichpunkte erfasst/);
  run("view='zug';previewUnit='Ambos';");
  assert.equal(run('rapportSlides().length'), 8);
  assert.equal(run("rapportSlides().some(s=>s.owner==='Bivio')"), false);
  run("rapportSlideIndex=1;");
  assert.match(run('rapportsPage()'), /data-rapport-add/);
});

test('presentation navigation bounds, section jump and keyboard preserve full contribution groups', async () => {
  const {run, click, handlers, content} = setup(); seedPresentation(run);
  await click({}, ['data-rapport-next']);
  assert.equal(run('rapportSlideIndex'), 1);
  await click({rapportJump:'d2'});
  assert.equal(run('rapportSlideIndex'), 17);
  assert.equal(run('rapportSection'), 'd2');
  await run('moveRapportSlide(999)');
  assert.equal(run('rapportSlideIndex'), 37);
  assert.match(run('rapportsPage()'), /Präsentation beenden/);
  const key = value => handlers.keydown.forEach(fn=>fn({key:value,target:{closest:()=>null,hasAttribute:()=>false},preventDefault(){}}));
  key('ArrowLeft');assert.equal(run('rapportSlideIndex'),36);
  content.querySelector=()=>({open:true});
  key('ArrowLeft');assert.equal(run('rapportSlideIndex'),36);
  key('Escape');assert.equal(run('rapportPresenting'),true);
  content.querySelector=()=>null;
  key('Escape');assert.equal(run('rapportPresenting'),false);
});

test('empty presentation contribution accepts new points and own points are editable in place', async () => {
  const {run, submit, click} = setup();seedPresentation(run);
  run("view='zug';previewUnit='Ambos';rapportSlideIndex=4;rapportSection='review';");
  assert.match(run('rapportsPage()'), /Keine Stichpunkte erfasst/);
  await submit('data-rapport-add',{text:'Verbindungen prüfen'},{rapportTopic:'Führung'});
  assert.equal(run('rapportPresenting'),true);
  assert.equal(run('rapportSlideIndex'),4);
  assert.match(run('rapportsPage()'), /Verbindungen prüfen/);
  const id=run('data.rapportPoints.r.at(-1).id');
  await click({rapportEdit:id});
  assert.match(run('rapportsPage()'), /rapport-edit-point/);
  await submit('data-rapport-point',{text:'Funkverbindungen prüfen'},{rapportPoint:id});
  assert.match(run('rapportsPage()'), /Funkverbindungen prüfen/);
  assert.equal(run('rapportPresenting'),true);
  run('rapportSlideIndex=0;');
  assert.doesNotMatch(run('rapportsPage()'), /data-rapport-add/);
  assert.doesNotMatch(run('rapportsPage()'), /data-rapport-edit=/);
});

test('ToDo popup creates and edits a task without leaving the active presentation slide', async () => {
  const {run, submit, content} = setup();seedPresentation(run);
  const dialog={isConnected:true,open:false,innerHTML:'',querySelector:()=>null,showModal(){this.open=true;}};
  content.querySelector=selector=>selector==='[data-rapport-todo-dialog]'?dialog:null;
  run('rapportSlideIndex=2;');
  await run("openRapportTodoPopup('a-p1')");
  assert.equal(dialog.open,true);
  assert.match(dialog.innerHTML,/Ambos Punkt eins/);
  assert.match(dialog.innerHTML,/data-rapport-todo-form/);
  assert.equal(run('data.todos.length'),0);
  await run('moveRapportSlide(3)');assert.equal(run('rapportSlideIndex'),2);
  await submit('data-rapport-todo-form',{title:'Nachfassen',priority:'A',assignee:'Kdo Z',date:'2026-12-12',time:'08:00',timePreset:''},{pointId:'a-p1',taskId:''});
  assert.equal(run('data.todos[0].title'),'Nachfassen');
  assert.equal(run('data.todos[0].priority'),'A');
  assert.equal(run('data.todos[0].assignee'),'Kdo Z');
  assert.equal(run('rapportPresenting'),true);
  assert.equal(run('rapportSlideIndex'),2);
  const taskId=run('data.todos[0].id');
  await submit('data-rapport-todo-form',{title:'Präzisiert',priority:'B',assignee:'Ambos',date:'',time:'',timePreset:''},{pointId:'a-p1',taskId});
  assert.equal(run('data.todos.length'),1);
  assert.equal(run('data.todos[0].title'),'Präzisiert');
  assert.equal(run('rapportSlideIndex'),2);
});

test('invalid or failed popup saves keep the presentation, task and entered values intact', async () => {
  const {context,run,submit} = setup(true);seedPresentation(run);
  const invalid=await submit('data-rapport-todo-form',{title:'Prüfen',priority:'B',assignee:'Ambos',date:'2026-12-12',time:'',timePreset:''},{pointId:'a-p1'});
  assert.match(invalid.error.textContent,/sowohl Datum als auch Zeit/);
  context.fetch=async()=>({ok:false,status:409,json:async()=>({error:'Versionskonflikt'})});
  const failed=await submit('data-rapport-todo-form',{title:'Prüfen',priority:'B',assignee:'Ambos',date:'',time:'',timePreset:''},{pointId:'a-p1'});
  assert.match(failed.error.textContent,/Versionskonflikt/);
  assert.equal(run('data.todos.length'),0);
  assert.equal(run('rapportPresenting'),true);
  assert.equal(failed.values.title,'Prüfen');
});

test('D Rap uses all nine topics, PALF on D+3 and D+2, and both participants on every slide', async () => {
  const {run,submit} = setup();
  await submit('data-rapport-create',{title:'D Rap',date:'2026-12-30',template:'drap'});
  assert.equal(run('selectedRapport().template'),'drap');
  assert.equal(run('rapportSection'),'personnel');
  assert.equal(run("currentRapportSections().map(([key])=>key).join(',')"),'personnel,material,ammunition,vehicles,food,finance,kp,d3,d2');
  assert.equal(run('rapportSlides().length'),30);
  assert.equal(run("new Set(rapportSlides().map(slide=>slide.owner)).size"),2);
  assert.equal(run("rapportSlides().every(slide=>['Kp Kdt','Kdo Z'].includes(slide.owner))"),true);
  run("rapportSection='d3';");
  assert.equal((run('rapportsPage()').match(/data-rapport-add /g)||[]).length,4);
  assert.match(run('rapportsPage()'),/02\.01\.2027/);
  await submit('data-rapport-add',{text:'Material für Folgephase prüfen'},{rapportTopic:'Logistik'});
  run("view='zug';previewUnit='Kdo Z';");
  assert.match(run('rapportsPage()'),/Material für Folgephase prüfen/);
  assert.equal((run('rapportsPage()').match(/data-rapport-add /g)||[]).length,4);
  run("rapportPresenting=true;rapportSlideIndex=14;");
  const slide=run('rapportsPage()');
  assert.match(slide,/D Rap/);
  assert.match(slide,/8\. D\+3/);
  assert.match(slide,/Keine Stichpunkte erfasst/);
});

test('D Rap and its tasks never appear in other unit views or their derived matrix blocks', async () => {
  const {run,submit,click} = setup();
  await submit('data-rapport-create',{title:'Privater D Rap',date:'2026-12-11',template:'drap'});
  await submit('data-rapport-add',{text:'Privater Punkt'},{rapportTopic:'Allgemeines'});
  const id=run('data.rapportPoints[rapportSelected][0].id');
  await click({rapportTodo:id});
  assert.equal(run('data.todos[0].sourceRapportTemplate'),'drap');
  run("data.todos[0].date='2026-12-12';data.todos[0].time='08:00';view='zug';previewUnit='Ambos';rapportSelected='';");
  assert.doesNotMatch(run('rapportsPage()'),/Privater D Rap/);
  assert.equal(run('filteredTasks().length'),0);
  assert.equal(run('todoMatrixEntries().length'),0);
  assert.equal(run('canEditTask(data.todos[0])'),false);
  run("previewUnit='Kdo Z';");
  assert.match(run('rapportsPage()'),/Privater D Rap/);
  assert.equal(run('filteredTasks().length'),1);
});

test('admin editor adds, reorders and saves templates while other roles cannot edit them', async () => {
  const {run,submit} = setup();
  assert.equal(run('rapportTemplateEditor()'),'');
  run("view='admin';");
  assert.match(run('rapportTemplateEditor()'),/Rapportvorlagen/);
  assert.match(run('rapportTemplateEditor()'),/Dürfen zu diesem Thema sprechen/);
  run("changeRapportTemplate({dataset:{rtAction:'duplicate',rtId:'drap'}})");
  const id=run('rapportTemplateSelected');
  run(`updateRapportTemplateField({dataset:{rtId:${JSON.stringify(id)},rtField:'label'},value:'Führungsrapport',type:'text'});`);
  run(`changeRapportTemplate({dataset:{rtAction:'section-add',rtId:${JSON.stringify(id)}}})`);
  const index=run('rapportTemplateDrafts.at(-1).sections.length-1');
  run(`changeRapportTemplate({dataset:{rtAction:'palf-add',rtId:${JSON.stringify(id)},rtSection:'${index}'}})`);
  assert.equal(run('rapportTemplateDrafts.at(-1).sections.at(-1).topics.length'),5);
  run(`changeRapportTemplate({dataset:{rtAction:'section-up',rtId:${JSON.stringify(id)},rtSection:'${index}'}})`);
  assert.equal(run(`rapportTemplateDrafts.at(-1).sections[${index-1}].label`),'Neuer Abschnitt');
  await submit('data-rapport-templates',{});
  assert.equal(run('data.rapportTemplates.length'),3);
  assert.equal(run('data.rapportTemplates.at(-1).label'),'Führungsrapport');
  run("view='kp';");
  assert.equal(run('rapportTemplateEditor()'),'');
  assert.match(run('rapportsPage()'),/Führungsrapport/);
  await submit('data-rapport-create',{title:'Führung',date:'2026-12-11',template:id});
  assert.equal(run('selectedRapport().structure.label'),'Führungsrapport');
});

test('configuring creators and topic rights controls new reports while snapshots stay stable', async () => {
  const {run,submit} = setup();
  await submit('data-rapport-create',{title:'Vorher',date:'2026-12-11',template:'kprap'});
  const old=run('rapportSelected');
  run("view='admin';rapportTemplateEditor();rapportTemplateDrafts[0].creators.push('Ambos');rapportTemplateDrafts[0].sections[0].topics.push({id:'extra',label:'Zusatzthema',contributors:['Ambos'],shared:false});");
  await submit('data-rapport-templates',{});
  run("view='zug';previewUnit='Ambos';rapportSelected='';");
  assert.match(run('rapportsPage()'),/data-rapport-create/);
  await submit('data-rapport-create',{title:'Nachher',date:'2026-12-12',template:'kprap'});
  assert.match(run('rapportsPage()'),/Zusatzthema/);
  await submit('data-rapport-add',{text:'Eigener Zusatzpunkt'},{rapportTopic:'extra'});
  assert.match(run('rapportsPage()'),/Eigener Zusatzpunkt/);
  run(`rapportSelected=${JSON.stringify(old)};`);
  assert.doesNotMatch(run('rapportsPage()'),/Zusatzthema/);
});

test('a conflicting admin save keeps the editable draft and last confirmed configuration', async () => {
  const {run,context,submit} = setup(true);
  run("view='admin';rapportTemplateEditor();rapportTemplateDrafts[0].label='Ungespeichert';");
  context.fetch=async()=>({ok:false,status:409,json:async()=>({error:'Vorlagen inzwischen geändert'})});
  const form=await submit('data-rapport-templates',{});
  assert.match(form.error.textContent,/inzwischen geändert/);
  assert.equal(run('data.rapportTemplates[0].label'),'KpRap');
  assert.equal(run('rapportTemplateDrafts[0].label'),'Ungespeichert');
});
