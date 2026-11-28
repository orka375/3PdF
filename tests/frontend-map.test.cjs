const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]).join('\n').replace('bootstrapMapSession();', '');
const catalogue = html.split('<script type="application/json" id="map-symbol-catalog">')[1].split('</script>')[0];
const short = 'https://s.geo.admin.ch/vfw5gv6nuls3';
const drawing = 'https://public.geo.admin.ch/api/kml/files/test-drawing';
const viewer = 'https://map.geo.admin.ch/#/map?lang=de&layers=ch.swisstopo.zeitreihen@year=1864,f;ch.bfs.gebaeude_wohnungs_register,f;KML%7C' + drawing + '@adminId=unused-token';
const collection = {type:'FeatureCollection',features:[{type:'Feature',properties:{name:'Testpunkt',color:'#ff0000'},geometry:{type:'Point',coordinates:[7.4,46.96]}}]};

function setup(server = true) {
  const stored = new Map(), message = {textContent:''}, controls = {innerHTML:''};
  const content = {querySelector:key => key === '[data-swisstopo-layers]' ? controls : null, querySelectorAll:()=>[], addEventListener(){}};
  const calls = [];
  const context = vm.createContext({structuredClone, Intl, Date, URL, URLSearchParams, TextEncoder, AbortSignal,
    crypto:require('node:crypto').webcrypto,
    document:{cookie:'', querySelector:key => key === '#map-symbol-catalog' ? {textContent:catalogue} : key === '#notice' ? message : content,
      querySelectorAll:()=>[], documentElement:{hasAttribute:()=>server}},
    localStorage:{getItem:key=>stored.get(key),setItem:(key,value)=>stored.set(key,value)},
    fetch:async url => {
      calls.push(url);
      return {ok:true,json:async()=>String(url).includes(encodeURIComponent(short)) ? {url:viewer} : {name:'Zeichnung',features:collection,skipped:0}};
    }
  });
  vm.runInContext(source, context);
  vm.runInContext('getSwisstopoWmtsCatalogue = async () => new Map();', context);
  const run = code => vm.runInContext(code, context);
  const submit = {disabled:false}, dialog = {open:true,close(){this.open=false;}};
  const form = {isConnected:true,elements:{url:{value:short}},closest:()=>dialog,
    querySelector:key=>key==='[type=submit]' ? submit : message};
  return {context,run,calls,stored,message,form,dialog,submit,controls};
}

test('short links are parsed without accepting credentials or unofficial hosts', () => {
  const {context,run} = setup();
  assert.equal(context.parseSwisstopoUrl(short)[0].kind, 'shortlink');
  for (const value of ['http://s.geo.admin.ch/abc', 'https://name:password@s.geo.admin.ch/abc',
    'https://s.geo.admin.ch:444/abc', 'https://s.geo.admin.ch.evil.test/abc']) assert.throws(()=>context.parseSwisstopoUrl(value));
  assert.equal(run("parseSwisstopoUrl('https://wms.geo.admin.ch/de/?LAYERS=ch.swisstopo.pixelkarte-farbe')[0].kind"), 'wms');
});

test('mixed viewer links preserve hidden official layers, time, opacity and public drawings', () => {
  const {context} = setup();
  const entries = context.parseSwisstopoUrl(viewer);
  assert.equal(entries.length, 3);
  assert.equal(entries[0].time, '1864');
  assert.equal(entries[0].visible, false);
  assert.equal(entries[1].visible, false);
  assert.equal(entries[2].kind, 'kml');
  assert.equal(entries[2].key, drawing);
  assert.equal(entries[2].visible, true);
  assert.equal(context.parseSwisstopoUrl('https://map.geo.admin.ch/#/map?layers=ch.swisstopo.pixelkarte-farbe,t,0.4')[0].opacity, 0.4);
  assert.throws(()=>context.parseSwisstopoUrl('https://map.geo.admin.ch/#/map?layers=KML|https://127.0.0.1/private'));
});

test('the complete shortlink import is atomic and persists reloadable layer references', async () => {
  const {context,run,form,stored,dialog,calls} = setup();
  await context.addSwisstopoLayers(form);
  assert.equal(dialog.open, false);
  assert.equal(run('swisstopoLayers.size'), 3);
  assert.equal(run("[...swisstopoLayers.values()].find(entry=>entry.kind==='kml').features.features.length"), 1);
  assert.equal(calls.length, 2);
  assert.ok(calls[0].includes(encodeURIComponent(short)));
  const saved = stored.get('3pdf-swisstopo-layers');
  assert.doesNotMatch(saved, /unused-token|adminId/);
  assert.equal(run('loadSwisstopoLayers().size'), 3);
  assert.equal(run("[...loadSwisstopoLayers().values()].find(entry=>entry.kind==='kml').key"), drawing);
});

test('a failed drawing leaves existing layers and the open form intact', async () => {
  const {context,run,form,dialog,message,submit} = setup();
  context.fetch = async url => String(url).includes(encodeURIComponent(short)) ? {ok:true,json:async()=>({url:viewer})} :
    {ok:false,status:404,json:async()=>({error:'Zeichnung nicht gefunden.'})};
  await context.addSwisstopoLayers(form);
  assert.equal(run('swisstopoLayers.size'), 0);
  assert.equal(dialog.open, true);
  assert.equal(submit.disabled, false);
  assert.match(message.textContent, /Zeichnung nicht gefunden/);
});

test('unofficial shortlink targets are rejected; local CORS failures explain the fallback', async () => {
  const {context} = setup();
  context.fetch = async () => ({ok:true,json:async()=>({url:'https://evil.test/'})});
  await assert.rejects(context.readSwisstopoUrl(short), /nicht auf map.geo.admin.ch/);
  const preview = setup(false);
  preview.context.fetch = async () => {throw new TypeError('CORS');};
  await assert.rejects(preview.context.readSwisstopoUrl(short), /Serveransicht/);
});

test('BLUE and RED show foreign unit entries read-only and own entries only once', () => {
  const {run} = setup();
  run("view='zug'; previewUnit='Ambos'; data.adminMapObjects=[{id:'own',layer:'myRED:Ambos',feature:{properties:{}}},{id:'red',layer:'myRED:Bivio',feature:{properties:{}}},{id:'blue',layer:'myBlue:Canale',feature:{properties:{}}}];");
  assert.equal(run("mapLayers().includes('BLUE') && mapLayers().includes('RED')"), true);
  assert.equal(run('visibleMapEntries().length'), 3);
  assert.equal(run("visibleMapEntries().find(entry=>entry.object.id==='own').editable"), true);
  assert.equal(run("visibleMapEntries().find(entry=>entry.object.id==='red').editable"), false);
  assert.equal(run("visibleMapEntries().find(entry=>entry.object.id==='blue').layer"), 'BLUE');
  assert.equal(run("writableMapLayers().includes('myRED:Bivio')"), false);
  run("visibleLayerPreferences.set(accountKey(), {BLUE:false});");
  assert.equal(run("visibleMapEntries().some(entry=>entry.object.id==='blue')"), false);
  run("visibleLayerPreferences.set(accountKey(), {myRED:false});");
  assert.equal(run("visibleMapEntries().find(entry=>entry.object.id==='own').layer"), 'RED');
  assert.equal(run("visibleMapEntries().find(entry=>entry.object.id==='own').editable"), false);
});

test('drawing overlays use GeoJSON, preserve style, escape labels and can be hidden', () => {
  const {context,run} = setup();
  let options, features, removed = 0;
  const layer = {addTo(){return this;}};
  context.testMap = {removeLayer(){removed++;}};
  context.testFeatures = collection;
  context.L = {geoJSON:(value, settings)=>{features=value;options=settings;return layer;},circleMarker(){}};
  run("adminMap=testMap; swisstopoLayers.set('drawing', {key:'drawing',kind:'kml',visible:true,opacity:0.5,features:testFeatures}); syncSwisstopoLayers();");
  assert.equal(features.features.length, 1);
  assert.equal(options.style(features.features[0]).color, '#ff0000');
  assert.equal(options.style(features.features[0]).opacity, 0.5);
  let label;
  options.onEachFeature({properties:{name:'<script>Test</script>'}}, {bindTooltip(value){label=value;}});
  assert.equal(label, '&lt;script&gt;Test&lt;/script&gt;');
  run("swisstopoLayers.get('drawing').visible=false; syncSwisstopoLayers();");
  assert.equal(removed, 1);
  assert.equal(run('swisstopoTileLayers.size'), 0);
});

test('a saved drawing reloads once and is rendered after the asynchronous request completes', async () => {
  const {context, run, calls} = setup();
  let rendered = 0;
  context.testMap = {removeLayer(){}};
  context.L = {geoJSON:()=>({addTo(){rendered++;return this;}})};
  context.drawingUrl = drawing;
  run("adminMap=testMap; swisstopoLayers.set(drawingUrl, parseSwisstopoUrl(drawingUrl)[0]); syncSwisstopoLayers(); syncSwisstopoLayers();");
  await run('swisstopoLoading.get(drawingUrl)');
  assert.equal(calls.length, 1);
  assert.equal(rendered, 1);
  assert.equal(run('swisstopoLayers.get(drawingUrl).layer'), 'Zeichnung');
  assert.equal(run('swisstopoLoading.size'), 0);
});
