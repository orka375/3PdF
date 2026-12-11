/* Compact workspace controls. Uses the application's existing permission and save paths. */
let mapBaseTiles = null;
function uiIcon(symbol, title, attributes = '') {
  return '<button type="button" class="secondary icon-button" title="' + esc(title) + '" aria-label="' + esc(title) + '" ' + attributes + '>' + symbol + '</button>';
}
function relativeUpdate(value) {
  const time = Date.parse(value);
  if (!Number.isFinite(time)) return '–';
  const minutes = Math.max(0, Math.floor((Date.now() - time) / 60000));
  return '<span data-relative-update="' + esc(value) + '" title="' + esc(reportTime(value)) + '">' +
    (minutes >= 60 ? Math.floor(minutes / 60) + ' h ' : '') + minutes % 60 + ' min</span>';
}
function personColumnPicker(kp) {
  const hidden = preferences().hiddenPersonColumns || [];
  return '<details class="column-picker"><summary title="Spalten">▥</summary>' + (kp ? personColumns : personColumns.slice(1)).map(([key,label]) =>
    '<label><input type="checkbox" data-person-column="' + key + '"' + (hidden.includes(key) ? '' : ' checked') + '> ' + label + '</label>').join('') + '</details>';
}
function countCellTone(column, value) {
  if (!(Number(value) > 0)) return '';
  return ['Tot','Vermisst','Gefangen','Verletzt','Defekt','Zerstört'].includes(column) ? 'count-danger' :
    ['Disp.','Urlaub','Wache','In Reparatur','Verbraucht'].includes(column) ? 'count-warning' : '';
}
function countRowActions(group, row) {
  const attributes = 'data-count-chapter="' + esc(group.chapter) + '" data-count-title="' + esc(group.title) + '" data-count-row="' + esc(row) + '"';
  return '<span class="count-row-actions">' + uiIcon('✎','Position umbenennen', attributes + ' data-count-action="rename"') +
    uiIcon('−','Position entfernen',attributes + ' data-count-action="remove"') + '</span>';
}
function vehicleSvg(vehicle) {
  const kind = String(vehicle.type || '').toLowerCase();
  const shapes = [
    [/eagle v$|eagle 5$/, 'M16 56 36 35h78l25 18h20v20H16z M48 39h25v15H34z M82 39h28l18 15H82z M77 35V23h34v12', [43,135]],
    [/eagle/, 'M20 52 48 31h59l29 21h20v21H20z M57 36h23v16H39z M88 36h16l20 16H88z', [47,133]],
    [/g-klasse/, 'M18 53h24V30h72l20 23h24v20H18z M49 35h28v18H49z M85 35h24l15 18H85z', [43,135]],
    [/duro/, 'M16 25h94v48H16z M110 40h29l22 20v13h-51z M117 45h19l14 15h-33z', [39,78,138]],
    [/anhänger|anhaenger/, 'M20 38h118v34H20z M138 67h28l9 6 M25 43h108', [65,105]],
    [/piranha|piranhja/, 'M12 55 35 35h103l28 20v18H12z M70 35V24h38v11', [32,68,104,140]],
    [/lkw/, 'M10 20h100v53H10z M110 31h32l23 22v20h-55z M119 37h19l15 16h-34z', [32,65,140]],
    [/jumpy/, 'M15 34h110l35 27v12H15z M105 39h17l23 20h-40z M25 40h65v18H25z', [40,135]],
    [/^pw$/, 'M15 57h23l23-23h55l28 23h19v16H15z M65 39h20v17H49z M92 39h20l20 17H92z', [43,136]]
  ];
  const shape = shapes.find(([pattern]) => pattern.test(kind));
  if (shape) return '<svg class="vehicle-svg" viewBox="0 0 180 100" role="img" aria-label="' + esc(vehicle.type) + '"><g fill="currentColor" fill-opacity=".15" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><path d="' + shape[1] + '"/>' + shape[2].map(x => '<circle cx="' + x + '" cy="75" r="12"/>').join('') + '</g></svg>';

  const type = String(vehicle.type || '').toLowerCase();
  const tracks = /pz|panzer/.test(type), cargo = /duro/.test(type), armored = /eagle/.test(type);
  const body = tracks ? '<path d="M28 52h125l-9-20H67L54 44H28z"/><path d="M81 32V19h40v13m-16-13 47-5"/>' :
    cargo ? '<path d="M17 28h93v45H17zM110 42h28l23 19v12h-51z"/><path d="M117 47h17l16 14h-33z"/>' :
    armored ? '<path d="M20 52 48 31h59l29 21h20v21H20z"/><path d="M57 36h23v16H39zM88 36h16l20 16H88zM77 31v-9h28v9"/>' :
    '<path d="M19 53h20l12-23h58l20 23h28v20H19z"/><path d="M57 35h21v18H48zM85 35h20l14 18H85z"/>';
  return '<svg class="vehicle-svg" viewBox="0 0 180 100" role="img" aria-label="' + esc(vehicle.type || 'Fahrzeug') + '"><g fill="currentColor" fill-opacity=".15" stroke="currentColor" stroke-width="3" stroke-linejoin="round">' + body +
    (tracks ? '<rect x="22" y="61" width="137" height="24" rx="12"/><circle cx="40" cy="73" r="7"/><circle cx="65" cy="73" r="7"/><circle cx="90" cy="73" r="7"/><circle cx="115" cy="73" r="7"/><circle cx="140" cy="73" r="7"/>' :
      '<circle cx="47" cy="75" r="13"/><circle cx="133" cy="75" r="13"/>' + (cargo ? '<circle cx="80" cy="75" r="13"/>' : '')) + '</g></svg>';
}
function vehicleCardLevel(label, value) {
  const percent = vehiclePercent(value);
  return '<span class="vehicle-card-level' + (vehicleLevelIsLow(percent) ? ' vehicle-level-low' : '') + '"><span>' + label + '</span><strong>' +
    (percent === null ? '–' : percent + ' %') + '</strong><meter min="0" max="100" value="' + (percent || 0) + '" aria-label="' + label + '"></meter></span>';
}
const supplyClassIds = ['I','II','III','IV','V','VI','VII','VIII'];
function sustainmentForm(unit, report, editable) {
  const values = report.sustainment || {};
  const input = (id,key,type,value) => editable ? '<input name="' + id + '-' + key + '" type="' + type + '" ' +
    (type === 'number' ? 'min="0" step="any"' : 'maxlength="80"') + ' value="' + esc(value ?? '') + '">' : esc(value ?? '–');
  return '<section class="status-group"><h3>Nachschubklassen I–VIII</h3><p class="muted">Richtwert aus verfügbarem Bestand und eigenem Tagesbedarf. Bezeichnungen und Mengeneinheiten sind anpassbar.</p><form data-sustainment="' + esc(unit) + '" class="form"><div class="table-scroll"><table><thead><tr>' +
    ['Klasse','Bezeichnung','Einheit','Bestand','Verbraucht','Bedarf / Tag','Durchhaltefähigkeit ≈'].map(text => '<th>' + text + '</th>').join('') + '</tr></thead><tbody>' + supplyClassIds.map(id => {
      const row = values[id] || {}, available = Math.max(0,(row.stock || 0)-(row.used || 0));
      const hours = row.daily > 0 ? available / row.daily * 24 : null;
      return '<tr><th>' + id + '</th>' + [['label','text'],['unit','text'],['stock','number'],['used','number'],['daily','number']].map(([key,type]) => '<td>' + input(id,key,type,row[key]) + '</td>').join('') +
        '<td data-supply-duration="' + id + '">' + (hours === null ? 'Bedarf fehlt' : Math.floor(hours / 24) + ' d ' + Math.floor(hours % 24) + ' h') + '</td></tr>';
    }).join('') + '</tbody></table></div>' + (editable ? '<button class="primary">Speichern</button>' : '') + '</form></section>';
}
async function changeCountRow(button) {
  const unit = selectedStatusUnit(), chapter = button.dataset.countChapter, title = button.dataset.countTitle, row = button.dataset.countRow;
  if (!unit || unit !== editUnit() || !reportTables[chapter]) return;
  const values = structuredClone(statusReport(unit)[chapter] || {});
  if (button.dataset.countAction === 'rename') {
    const name = prompt('Bezeichnung', values._labels?.[title]?.[row] || row)?.trim();
    if (!name || name.length > 120) return;
    values._labels ||= {}; values._labels[title] ||= {}; values._labels[title][row] = name;
  } else {
    values._hidden ||= {}; const hidden = new Set(values._hidden[title] || []);
    if (button.dataset.countAction === 'restore') hidden.delete(row); else hidden.add(row);
    values._hidden[title] = [...hidden];
  }
  if (await saveStatusReport(unit,{[chapter]:values},'Position gespeichert.')) render();
}
function importedPointMarker(feature, latlng, style) {
  const props = feature.properties || {};
  if (props.iconUrl && /^https:\/\/(?:[^/]+\.)?(?:geo\.admin\.ch|swisstopo\.admin\.ch)\//i.test(props.iconUrl)) {
    const size = Math.min(160,Math.max(8,32 * (props.iconScale ?? 1)));
    const x = props.iconAnchorX ?? .5, y = props.iconAnchorY ?? 0;
    return L.marker(latlng,{icon:L.divIcon({className:'imported-map-icon',html:'<img src="' + esc(props.iconUrl) + '" alt="" style="width:100%;height:100%;transform:rotate(' + Number(props.iconHeading || 0) + 'deg)">',
      iconSize:[size,size],iconAnchor:[size*x,size*(1-y)]})});
  }
  return L.circleMarker(latlng,{...style,radius:props.iconScale === 0 ? 0 : 7});
}
function parseSwisstopoDrawing(text, sourceUrl) {
  const xml=new DOMParser().parseFromString(text,'application/xml');
  if(xml.querySelector('parsererror'))throw new Error('Die Zeichnung enthält ungültiges KML.');
  const children=(node,name)=>[...(node?.children||[])].filter(item=>item.localName===name);
  const child=(node,name)=>children(node,name)[0];
  const path=(node,names)=>names.split('/').reduce((parent,name)=>child(parent,name),node);
  const read=(node,names,fallback='')=>path(node,names)?.textContent.trim() || fallback;
  const styles=new Map([...xml.getElementsByTagNameNS('*','Style')].filter(node=>node.id).map(node=>[node.id,node]));
  for(const node of xml.getElementsByTagNameNS('*','StyleMap')) {
    const normal=children(node,'Pair').find(pair=>read(pair,'key')==='normal');
    if(normal)styles.set(node.id,styles.get(read(normal,'styleUrl').replace(/^#/,'')));
  }
  const color=(raw,fallback)=>/^[a-f\d]{8}$/i.test(raw)?{color:'#'+raw.slice(6,8)+raw.slice(4,6)+raw.slice(2,4),opacity:parseInt(raw.slice(0,2),16)/255}:{color:fallback,opacity:1};
  const coordinates=node=>read(node,'coordinates').split(/\s+/).filter(Boolean).map(value=>value.split(',').slice(0,2).map(Number));
  const features=[];let skipped=0;
  for(const placemark of xml.getElementsByTagNameNS('*','Placemark')) {
    const style=child(placemark,'Style')||styles.get(read(placemark,'styleUrl').replace(/^#/,''));
    const line=color(read(style,'LineStyle/color')||read(style,'IconStyle/color'),'#154e9d'),fill=color(read(style,'PolyStyle/color'),line.color);
    const props={name:read(placemark,'name'),color:line.color,opacity:line.opacity,weight:Number(read(style,'LineStyle/width','3')),fillColor:fill.color,fillOpacity:fill.opacity,fill:read(style,'PolyStyle/fill')!=='0',stroke:read(style,'PolyStyle/outline')!=='0',iconScale:Number(read(style,'IconStyle/scale','1')),iconHeading:Number(read(style,'IconStyle/heading','0'))};
    const href=read(style,'IconStyle/Icon/href');if(href){try{props.iconUrl=new URL(href,sourceUrl).href;}catch{}}
    const hotspot=path(style,'IconStyle/hotSpot');
    if(hotspot)for(const axis of ['x','y']){const coordinate=Number(hotspot.getAttribute(axis) || '.5');props['iconAnchor'+axis.toUpperCase()]=hotspot.getAttribute(axis+'units')==='pixels'?coordinate/32:coordinate;}
    for(const node of placemark.getElementsByTagNameNS('*','*')) {
      const type=node.localName;if(!['Point','LineString','Polygon'].includes(type))continue;
      let points=type==='Polygon'?[...node.getElementsByTagNameNS('*','LinearRing')].map(coordinates):coordinates(node);
      const flattened=type==='Polygon'?points.flat():points;
      if(!flattened.length||flattened.length>1000||flattened.some(point=>point.length!==2||!Number.isFinite(point[0])||!Number.isFinite(point[1])||Math.abs(point[0])>180||Math.abs(point[1])>90)){skipped++;continue;}
      if(type==='Point')points=points[0];
      features.push({type:'Feature',properties:{...props},geometry:{type,coordinates:points}});
      if(features.length>500)throw new Error('Maximal 500 Kartenobjekte pro Zeichnung.');
    }
  }
  if(!features.length)throw new Error('Keine unterstützten Zeichenobjekte im Layer.');
  return {name:xml.getElementsByTagNameNS('*','Document')[0]?.getElementsByTagNameNS('*','name')[0]?.textContent || 'Swisstopo-Zeichnung',features:{type:'FeatureCollection',features},skipped};
}
function arrangeMapWorkspace() {
  const map = content.querySelector('#geo-map');
  if (!map || map.closest('.map-workspace')) return;
  const detail = map.parentElement, workspace = document.createElement('div'), sidebar = document.createElement('aside'), canvas = document.createElement('div');
  workspace.className = 'map-workspace'; sidebar.className = 'map-sidebar'; sidebar.setAttribute('aria-label','Kartenlayer und Werkzeuge'); canvas.className = 'map-canvas';
  detail.insertBefore(workspace,map); workspace.append(sidebar,canvas); canvas.append(map);
  for (const element of [...detail.children]) {
    if (element.matches('.map-layers,.map-target,.map-tools,details.block')) sidebar.append(element);
  }
  sidebar.querySelector('.map-target')?.remove();
  const layerList = sidebar.querySelector('.map-layers');
  if (layerList) {
    for (const label of layerList.querySelectorAll('label')) {
      const key = label.querySelector('[data-map-layer]')?.dataset.mapLayer;
      if (!key) continue;
      const source = writableMapLayers().find(value => value === key || value.split(':')[0] === key);
      const caption = label.querySelector('.map-layer-name');
      if (caption) caption.textContent = preferences().mapLayerLabels?.[key] || caption.textContent;
      if (source) {
        label.classList.toggle('active-map-layer',source === activeMapLayer());
        label.insertAdjacentHTML('beforeend',uiIcon('✎','Als Zeichenlayer wählen','data-select-layer="' + esc(source) + '"'));
        label.addEventListener('click',event => { if (event.target.closest('input,button')) return; event.preventDefault(); setDrawingLayer(source); });
      }
      label.insertAdjacentHTML('beforeend',uiIcon('⋯','Layer umbenennen','data-rename-layer="' + esc(key) + '"'));
    }
  }
  const heading = detail.querySelector('.map-list-heading'), records = detail.querySelector('[data-map-records]');
  if (heading && records) { const list = document.createElement('details'); list.className='map-entry-drawer'; list.innerHTML='<summary>Karteneinträge</summary>'; list.append(records); detail.append(list); heading.remove(); }
  sidebar.querySelector('[data-own-location]')?.closest('.map-tools')?.remove();
  const controls = document.createElement('div'); controls.className='map-device-controls';
  controls.innerHTML=uiIcon('◎','Mein Standort','data-device-location')+uiIcon('◉','Kartenhintergrund ein-/ausblenden','data-toggle-map-background');
  canvas.append(controls);
  controls.addEventListener('click',event => { if(event.target.closest('[data-device-location]')) showOwnLocation(); });
  requestAnimationFrame(() => adminMap?.invalidateSize());
}
function setDrawingLayer(source) {
  if (!writableMapLayers().includes(source)) return;
  drawingLayerPreferences.set(accountKey(),source); render();
}
function decorateWorkspace() {
  for (const paragraph of content.querySelectorAll(':scope > p')) if (/^(Zugführer ·|Kp-Kommandant$|Detachement ·)/.test(paragraph.textContent.trim())) paragraph.remove();
  for (const section of content.querySelectorAll('.status-chapter')) {
    const title = section.querySelector(':scope > h2');
    if (title?.textContent === 'MBG') section.classList.add('mbg-chapter');
    if (title?.textContent === 'Allgemein' && !title.closest('.chapter-heading')) {
      const row=document.createElement('div'); row.className='chapter-heading'; section.insertBefore(row,title); row.append(title);
      const timestamp=section.querySelector(':scope > p'); if(timestamp) row.append(timestamp);
    }
  }
  for (const form of content.querySelectorAll('[data-report-counts]')) if (!form.querySelector('[data-hidden-counts]')) {
    const values=statusReport(selectedStatusUnit())[form.dataset.reportCounts] || {};
    const hidden=Object.entries(values._hidden || {}).flatMap(([title,rows]) => rows.map(row => uiIcon('↶','Position ' + row + ' wiederherstellen',
      'data-count-action="restore" data-count-chapter="' + esc(form.dataset.reportCounts) + '" data-count-title="' + esc(title) + '" data-count-row="' + esc(row) + '"'))).join('');
    const holder=document.createElement('div'); holder.dataset.hiddenCounts=''; holder.innerHTML=hidden; form.append(holder);
  }
  const vehicleForm=content.querySelector('form[data-vehicle]');
  if(vehicleForm && !vehicleForm.querySelector('[data-delete-vehicle]')) vehicleForm.insertAdjacentHTML('beforeend',uiIcon('🗑','Fahrzeug entfernen','data-delete-vehicle="'+esc(vehicleForm.dataset.vehicle)+'"'));
  const personForm=content.querySelector('form[data-person]');
  if(personForm && !personForm.querySelector('[data-delete-person]')) personForm.insertAdjacentHTML('beforeend',uiIcon('🗑','Person entfernen','data-delete-person="'+esc(personForm.dataset.person)+'"'));
  const names = {'Informationen':'ⓘ','Kopieren':'⧉','Einfügen':'▣','Dafür stimmen':'👍','Stimme zurücknehmen':'👍','Öffnen':'↗','Neu laden':'↻','Aktualisieren':'↻','Bearbeiten':'✎','Entfernen':'🗑','Löschen':'🗑','Schliessen':'×','Abbrechen':'×','Speichern':'✓','Hinzufügen':'＋','New Mission':'＋','Präsentationsmodus starten':'▶','Präsentation beenden':'⏹','← Zurück':'←','Weiter →':'→','Swisstopo-Layer per URL':'🌐','KADAS-Layer importieren':'⇧','+ Signatur':'＋','Filter zurücksetzen':'↶'};
  for(const button of content.querySelectorAll('button')) if(!button.dataset.iconConverted && names[button.textContent.trim()]) {
    const text=button.textContent.trim(); button.title ||= button.getAttribute('aria-label') || text; button.setAttribute('aria-label',button.title);
    button.textContent=names[text]; button.dataset.iconConverted=''; button.classList.add('icon-button');
  }
  for(const table of content.querySelectorAll('table')) {
    const key=section+'|'+(table.closest('[aria-label]')?.getAttribute('aria-label') || table.className || '')+'|'+[...table.querySelectorAll('thead th')].map(th=>th.textContent.trim()).join('|');
    [...table.querySelectorAll('thead th')].forEach((th,index)=>{
      if(th.querySelector('.column-resize'))return;
      const width=preferences().columnWidths?.[key]?.[index]; if(width) th.style.width=width+'px';
      const handle=document.createElement('span'); handle.className='column-resize'; handle.setAttribute('role','separator'); handle.setAttribute('aria-label','Spaltenbreite ändern'); handle.tabIndex=0; th.append(handle);
      const storeWidth=value=>{const own=data.preferences[accountKey()] ||= {}; own.columnWidths ||= {}; own.columnWidths[key] ||= {}; own.columnWidths[key][index]=value; th.style.width=value+'px';};
      handle.addEventListener('pointerdown',event=>{event.preventDefault();event.stopPropagation();const start=event.clientX,width=th.getBoundingClientRect().width;handle.setPointerCapture(event.pointerId);
        const move=e=>storeWidth(Math.max(44,width+e.clientX-start));const end=()=>{handle.removeEventListener('pointermove',move);handle.removeEventListener('pointerup',end);save('',undefined,false);};handle.addEventListener('pointermove',move);handle.addEventListener('pointerup',end,{once:true});});
      handle.addEventListener('keydown',event=>{if(!['ArrowLeft','ArrowRight'].includes(event.key))return;event.preventDefault();storeWidth(Math.max(44,th.getBoundingClientRect().width+(event.key==='ArrowRight'?12:-12)));save('',undefined,false);});
    });
  }
  if(section==='map') arrangeMapWorkspace();
}
function installWorkspaceUI() {
  const baseRender=render; render=function(){baseRender();decorateWorkspace();};
  let pending=false;
  new MutationObserver(()=>{if(pending)return;pending=true;queueMicrotask(()=>{pending=false;decorateWorkspace();});}).observe(content,{childList:true,subtree:true});
  content.addEventListener('click',async event=>{
    const button=event.target.closest('button'); if(!button)return;
    try {
      if(button.hasAttribute('data-count-action')) await changeCountRow(button);
      if(button.hasAttribute('data-select-layer')) setDrawingLayer(button.dataset.selectLayer);
      if(button.hasAttribute('data-rename-layer')) { const key=button.dataset.renameLayer,name=prompt('Layername',preferences().mapLayerLabels?.[key] || mapLayerLabel(key))?.trim(); if(name&&name.length<=80){const own=data.preferences[accountKey()] ||= {};own.mapLayerLabels ||= {};own.mapLayerLabels[key]=name;save('Layer umbenannt.');} }
      if(button.hasAttribute('data-toggle-map-background')&&adminMap&&mapBaseTiles){const own=data.preferences[accountKey()] ||= {};own.hideMapBackground=adminMap.hasLayer(mapBaseTiles);if(own.hideMapBackground)adminMap.removeLayer(mapBaseTiles);else mapBaseTiles.addTo(adminMap);save('',undefined,false);button.setAttribute('aria-pressed',String(own.hideMapBackground));}
      if(button.hasAttribute('data-training-export')) exportTraining(content.querySelector('[data-training-export-format]').value);
      if(button.hasAttribute('data-share-new-folder')) content.querySelector('[data-share-folder-dialog]')?.showModal();
      if(button.hasAttribute('data-share-row-upload')) {const dialog=content.querySelector('[data-share-upload-dialog]');dialog.querySelector('form').dataset.uploadFolder=button.dataset.shareRowUpload;dialog.showModal();dialog.querySelector('input[type=file]').click();}
      if(button.hasAttribute('data-share-dialog-close')) button.closest('dialog')?.close();
      if(button.hasAttribute('data-delete-vehicle')) {const item=data.vehicles.find(row=>row.id===button.dataset.deleteVehicle&&row.unit===editUnit());if(item&&await saveStatusReport(item.unit,{fleet:data.vehicles.filter(row=>row.unit===item.unit&&row.id!==item.id)},'Fahrzeug entfernt.'))render();}
      if(button.hasAttribute('data-delete-person')) {const item=data.people.find(row=>row.id===button.dataset.deletePerson&&row.unit===editUnit());if(item){if(serverMode){if(!await persistPeople(button.closest('form'),[],[{id:item.id,version:item.version}]))return;}else data.people=data.people.filter(row=>row.id!==item.id);personEditing='';save('Person entfernt.',item.unit);}}
    } catch(error){notice.textContent=error.message;}
  });
  content.addEventListener('change',event=>{const field=event.target;if(field.hasAttribute('data-person-column')) {const hidden=new Set(preferences().hiddenPersonColumns||[]);if(field.checked)hidden.delete(field.dataset.personColumn);else hidden.add(field.dataset.personColumn);if(hidden.size>=personColumns.length-1)hidden.delete('name');(data.preferences[accountKey()] ||= {}).hiddenPersonColumns=[...hidden];save('');}});
  content.addEventListener('input',event=>{
    const field=event.target;
    if(field.hasAttribute('data-count-column')) {
      field.closest('td').className=countCellTone(field.dataset.countColumn,field.value);
      const row=field.closest('tr'),cells=[...row.querySelectorAll('input[type=number]')];
      const stock=cells.find(input=>/:(Bestand|Total)$/.test(input.name));
      const available=row.querySelector('[data-available]');
      if(available&&stock)available.textContent=stock.value===''?'–':Number(stock.value)-cells.filter(input=>input!==stock).reduce((sum,input)=>sum+Number(input.value||0),0);
    }
    if (field.name === 'hours' && field.closest('[data-simple-status="food"]')) field.closest('form').querySelector('[data-food-hours]').textContent = field.value + ' h';
    const form=field.closest('[data-sustainment]');if(form){const fields=new FormData(form);for(const id of supplyClassIds){const stock=Number(fields.get(id+'-stock')),used=Number(fields.get(id+'-used')),daily=Number(fields.get(id+'-daily'));form.querySelector('[data-supply-duration="'+id+'"]').textContent=daily>0?(Math.max(0,stock-used)/daily).toFixed(1)+' d':'Bedarf fehlt';}}
  });
  content.addEventListener('submit',async event=>{
    const form=event.target;
    if (form.dataset.simpleStatus) {
      event.preventDefault();
      const unit=selectedStatusUnit(), chapter=form.dataset.simpleStatus;
      if(unit!==editUnit())return;
      const fields=new FormData(form), values={};
      if(chapter==='food') values.hours=Number(fields.get('hours'));
      else for(const type of ammunitionTypes) {
        const row={};
        for(const key of ['percent','maximum']) { const raw=fields.get(type+'-'+key); if(raw!==null && raw!=='') row[key]=Number(raw); }
        if(Object.keys(row).length) values[type]=row;
      }
      if(await saveStatusReport(unit,{[chapter]:values},'Status gespeichert.',undefined,form))render();
      return;
    }
    if(!form.hasAttribute('data-sustainment'))return;event.preventDefault();
    const unit=form.dataset.sustainment;if(unit!==editUnit())return;const fields=new FormData(form),values={};
    for(const id of supplyClassIds){const row={label:String(fields.get(id+'-label')||''),unit:String(fields.get(id+'-unit')||'')};for(const key of ['stock','used','daily'])row[key]=Number(fields.get(id+'-'+key)||0);if(row.used>row.stock){notice.textContent='Verbrauch übersteigt Bestand bei Klasse '+id;return;}values[id]=row;}
    try{if(await saveStatusReport(unit,{sustainment:values},'Nachschubklassen gespeichert.',undefined,form))render();}catch(error){notice.textContent=error.message;}
  });
  setInterval(()=>{for(const span of content.querySelectorAll('[data-relative-update]'))span.outerHTML=relativeUpdate(span.dataset.relativeUpdate);},60000);
}
