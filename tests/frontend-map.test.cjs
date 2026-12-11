const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = require('./app-source.cjs')(html);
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
    document:{addEventListener(){}, cookie:'', querySelector:key => key === '#map-symbol-catalog' ? {textContent:catalogue} : key === '#notice' ? message : content,
      querySelectorAll:()=>[], documentElement:{getAttribute:()=>null,hasAttribute:()=>server}},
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


test('formation editor follows regulation 52.003 chapter 2.1.1: selectable hierarchy, no free symbol override', () => {
  const {context,run}=setup();
  assert.equal(run("mapSymbolFields.C.options.find(option=>option[1]==='Zug')[0]"), '●●●');
  assert.equal(context.mapFieldValueValid('C','●●●'), true);
  assert.equal(context.mapFieldValueValid('C','drei Punkte'), false);
  assert.equal(context.mapFieldValueValid('H','+'), true);
  assert.equal(context.mapFieldValueValid('H','beliebig'), false);
  for (const key of ['Atext','Btext','Ctext']) {
    assert.equal(run("mapSymbols['svg:formation'].fields.includes("+JSON.stringify(key)+")"), false);
  }
});

test('free point, line and area symbols have persistable style fields and validated colours', () => {
  const {context,run}=setup();
  assert.equal(context.mapFieldValueValid('lineColor','#2357ab'), true);
  assert.equal(context.mapFieldValueValid('lineColor','red'), false);
  assert.equal(context.mapFieldValueValid('lineWidth','11'), false);
  assert.equal(context.mapFieldValueValid('areaOpacity','0.2'), true);
  assert.equal(context.mapFieldValueValid('areaOpacity','0.37'), false);
  assert.equal(run("mapValuesWithDefaultStyle('room',mapSymbols['svg:point']).fillColor"), '#93c5fd');
  assert.equal(run("mapSymbols['svg:area'].fields.includes('fillColor')"), true);
  assert.match(html,/data-map-edit-dialog/);
  assert.match(html,/data-map-pdf-form/);
  assert.match(html,/data-map-default-form/);
});

test('editable free point markers are interactive at Leaflet construction', () => {
  const {context,run}=setup();
  context.L={circleMarker:(point,options)=>({point,options})};
  const output=run("leafletGeometry('Point',[[46.9,7.4]],{},'svg:point',{lineColor:'#123456',fillColor:'#abcdef',size:'100',areaOpacity:'0.4'},null,null,null,true)");
  assert.equal(output.options.interactive, true);
  assert.equal(output.options.fillColor, '#abcdef');
  assert.equal(output.options.radius, 10);
  const readonly=run("leafletGeometry('Point',[[46.9,7.4]],{},'svg:point',{size:'72'},null,null,null,false)");
  assert.equal(readonly.options.interactive, false);
});

test('duplication produces an independent, visibly shifted editable map draft', () => {
  const {context,run}=setup();
  let draft;
  context.beginMapEdit=record=>{draft=record;};
  const ui=context.document.querySelector('#content');
  const originalQuery=ui.querySelector;
  ui.querySelector=key=>key==='[data-map-instruction]'?{set textContent(value){}}:originalQuery(key);
  context.mapTestMap={
    project:point=>({x:point[1]*1000,y:point[0]*1000}),
    unproject:point=>({lat:point[1]/1000,lng:point[0]/1000})
  };
  run("view='zug';previewUnit='Ambos';adminMap=mapTestMap;");
  context.duplicateMapRecord({id:'original',title:'Phasenlinie ALPHA',kind:'access',layer:'myRED:Ambos',
    feature:{properties:{symbol:'svg:line',symbolValues:{lineColor:'#171717'}},
      geometry:{type:'LineString',coordinates:[[7.4,46.9],[7.41,46.91]]}}});
  assert.ok(draft);
  assert.equal(draft.id,undefined);
  assert.equal(draft.title,'Phasenlinie ALPHA (Kopie)');
  assert.equal(draft.points.length,2);
  assert.ok(draft.points[0][0]>46.9);
});


test('regulation-specific tactical line defaults remain black until explicitly overridden', () => {
  const {run}=setup();
  assert.equal(run("mapValuesWithDefaultStyle('access',mapSymbols['svg:tactical:phase']).lineColor"), '#171717');
  run("data.preferences[accountKey()]={mapStyles:{access:{lineColor:'#123456',lineWidth:'4',lineStyle:'dashed'}}};");
  assert.equal(run("mapValuesWithDefaultStyle('access',mapSymbols['svg:tactical:phase']).lineColor"), '#123456');
});


test('PDF print layout supports A4/A3 portrait and landscape without clipping', () => {
  const {context,run}=setup();
  const crop={x:10,y:15,width:420,height:280,mapWidth:1000,mapHeight:600};
  for(const paper of ['A4','A3'])for(const orientation of ['portrait','landscape']){
    const layout=run("mapPrintPageGeometry('"+paper+"','"+orientation+"',true,"+JSON.stringify(crop)+")");
    assert.ok(layout.scale>0);
    assert.ok(layout.left>=0 && layout.top>=0);
    const printableWidth=layout.mapWidth*96/25.4;
    const printableHeight=layout.mapHeight*96/25.4;
    assert.ok(layout.left+crop.width*layout.scale<=printableWidth+0.001);
    assert.ok(layout.top+crop.height*layout.scale<=printableHeight+0.001);
    assert.equal(layout.width>layout.height,orientation==='landscape');
    assert.equal(layout.width===420||layout.height===420,paper==='A3');
  }
  assert.match(html,/data-map-print-select-info/);
  assert.match(html,/data-map-preview-frame/);
  assert.match(html,/data-map-pdf-print/);
});

test('print cropping uses only the chosen map rectangle', () => {
  const {context,run}=setup();
  context.printTestMap={
    getSize:()=>({x:1000,y:600}),
    latLngToContainerPoint:point=>({x:point.lng,y:point.lat})
  };
  run("adminMap=printTestMap;mapPrintBounds={getNorthWest:()=>({lng:100,lat:80}),getSouthEast:()=>({lng:630,lat:440})};");
  const crop=run("mapPrintCrop()");
  assert.equal(crop.x,100);
  assert.equal(crop.y,80);
  assert.equal(crop.width,530);
  assert.equal(crop.height,360);
  run("mapPrintBounds=null");
  assert.equal(run("mapPrintCrop().width"),1000);
});

test('PDF preview is isolated from the old blank-page print CSS', () => {
  const {run}=setup();
  assert.equal(run("typeof mapPrintFrameDocument"),'function');
  assert.equal(run("typeof printMapToPdf"),'function');
  assert.match(html,/Druckansicht wird vorbereitet/);
  assert.match(html,/zwei gegenüberliegende Ecken auf der Karte anklicken/);
});


test('editing an existing tactical symbol opens the editor directly without the signature gallery', () => {
  const {context,run}=setup();
  const ui=context.document.querySelector('#content');
  const gallery={open:true,close(){this.open=false;}};
  let focused=0;
  ui.querySelector=key=>key==='[data-map-gallery]'?gallery:
    key==='[data-map-operation] input[name="title"]'?{focus(){focused++;}}:null;
  run("view='zug';previewUnit='Ambos';adminMap={};data.adminMapObjects=["+
    "{id:'existing',kind:'room',title:'Zug Alpha',layer:'myRED:Ambos',"+
    "feature:{type:'Feature',properties:{symbol:'svg:formation',symbolValues:{C:'●●●'}},"+
    "geometry:{type:'Point',coordinates:[7.44,46.94]}}}];");
  run("focusMapObject=()=>{};beginMapEdit=record=>{globalThis.openedMapRecord=record;};"+
    "openMapGallery=()=>{throw new Error('Signaturauswahl darf beim Bearbeiten nicht öffnen');};");
  context.startMapModify('existing');
  assert.equal(gallery.open,false);
  assert.equal(context.openedMapRecord.id,'existing');
  assert.equal(context.openedMapRecord.title,'Zug Alpha');
  assert.equal(context.openedMapRecord.values.C,'●●●');
  assert.equal(focused,1);
});

test('signature gallery is explicit and restricted to replacement when editing an object', () => {
  const {context,run}=setup();
  const ui=context.document.querySelector('#content');
  const search={value:'',focus(){}},filter={value:'',disabled:false};
  const title={textContent:''},category={value:''};
  const gallery={open:false,dataset:{},
    querySelector:key=>({
      '[data-map-search]':search,'[data-map-filter]':filter,
      '[data-map-category]':category,'#map-gallery-title':title
    })[key],
    showModal(){this.open=true;},
    close(){this.open=false;}
  };
  ui.querySelector=key=>key==='[data-map-gallery]'?gallery:null;
  run("view='zug';previewUnit='Ambos';adminMap={};geometryEdit={kind:'room',symbol:'svg:formation'};renderMapGallery=()=>{};");
  context.openMapGallery('new');
  assert.equal(gallery.open,false);
  context.openMapGallery('replace');
  assert.equal(gallery.open,true);
  assert.equal(gallery.dataset.mode,'replace');
  assert.equal(title.textContent,'Signaturtyp ändern');
  assert.equal(filter.value,'room');
  assert.equal(filter.disabled,true);
  gallery.close();
  run("geometryEdit=null;");
  context.openMapGallery('replace');
  assert.equal(gallery.open,false);
  context.openMapGallery('new');
  assert.equal(gallery.open,true);
  assert.equal(gallery.dataset.mode,'new');
  assert.equal(title.textContent,'Signatur auswählen');
  assert.equal(filter.disabled,false);
});
