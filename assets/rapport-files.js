// Rapport attachments are ordinary immutable files in the shared library.
let rapportFilesOverviewId = '', rapportFilesOverviews = {}, rapportFilesBusy = false;

function rapportPointFiles(point) {
  return serverMode ? point.files || [] : (data.sharedFiles || []).filter(file => file.pointId === point.id);
}

function rapportFileCount(report) {
  return serverMode ? report.fileCount || 0 : (data.sharedFiles || []).filter(file => file.rapportId === report.id).length;
}

function rapportFileDownload(file) {
  return serverMode ? '<a class="secondary" download href="/api/files/' + encodeURIComponent(file.id) + '/download/">Herunterladen</a>' :
    '<button type="button" class="secondary" data-rapport-file-download="' + esc(file.id) + '">Herunterladen</button>';
}

function rapportPointFileButton(point) {
  const count = rapportPointFiles(point).length;
  return count || rapportPointReadable(point) ? '<button type="button" class="secondary" data-rapport-point-files="' + esc(point.id) + '">' +
    (count ? 'Dateien (' + count + ')' : '+ Dateien') + '</button>' : '';
}

function rapportPointFileNames(point) {
  const files = rapportPointFiles(point);
  return files.length ? '<ul class="rapport-attachment-names" aria-label="Dateianhänge">' + files.map(file => '<li>' + esc(file.name) + '</li>').join('') + '</ul>' : '';
}

function rapportFilesDialogShell() {
  return '<dialog class="rapport-todo-dialog rapport-files-dialog" data-rapport-files-dialog aria-labelledby="rapport-files-title"></dialog>';
}

function rapportFileRows(files, context = false) {
  return files.length ? '<div class="table-scroll"><table class="rapport-files-table"><thead><tr><th scope="col">Datei</th>' +
    (context ? '<th scope="col">Zuordnung</th>' : '') + '<th scope="col">Grösse</th><th scope="col">Aktionen</th></tr></thead><tbody>' +
    files.map(file => '<tr><th scope="row">' + esc(file.name) + '</th>' + (context ? '<td>' + esc(file.section + ' / ' + file.owner + ' / ' + file.topic) + '</td>' : '') +
      '<td>' + shareSize(file.size) + '</td><td><div class="share-actions">' + rapportFileDownload(file) +
      '<button type="button" class="secondary" data-rapport-share-folder="' + esc(file.folderId || file.folder || '') + '">Im Share öffnen</button></div></td></tr>').join('') +
    '</tbody></table></div>' : '<p class="muted">Noch keine Dateien hochgeladen.</p>';
}

function openRapportPointFiles(id) {
  if (rapportBusy || rapportFilesBusy) return;
  const point = (data.rapportPoints[rapportSelected] || []).find(row => row.id === id && rapportPointReadable(row));
  const dialog = content.querySelector('[data-rapport-files-dialog]');
  if (!point || !dialog) return;
  dialog.dataset.reportId = rapportSelected;
  dialog.dataset.pointId = id;
  dialog.innerHTML = '<div class="rapport-heading"><h2 id="rapport-files-title">Dateien zum Rapportpunkt</h2>' +
    '<button type="button" class="secondary" data-rapport-files-close>Schliessen</button></div><p>' + esc(point.text) + '</p>' +
    '<div data-rapport-files-list>' + rapportFileRows(rapportPointFiles(point)) + '</div>' +
    (rapportPointReadable(point) ? '<form class="form rapport-file-upload" data-rapport-files-upload data-point-id="' + esc(id) + '">' +
      '<label>Dateien auswählen<input type="file" name="files" multiple required></label>' +
      '<p class="rapport-share-notice">Diese Dateien sind im gemeinsamen Share für alle Benutzer sichtbar – auch wenn der Rapport oder dieser Punkt eingeschränkt ist.</p>' +
      '<small>Maximal 50 MB pro Datei. Eine neue Fassung wird als zusätzliche Datei gespeichert.</small>' +
      '<button type="submit" class="primary">Dateien hochladen</button></form>' : '') +
    '<p role="status" data-rapport-files-progress></p><p role="alert" data-rapport-files-error></p>';
  dialog.showModal();
}

function rapportFilesOverview(report) {
  const state = rapportFilesOverviews[report.id];
  if (!state || state.loading) return '<p role="status">Dateien werden geladen …</p>';
  return '<section class="rapport-file-overview" aria-label="Dateien zu ' + esc(report.title) + '"><div class="rapport-heading"><h3>Dateien dieses Rapports</h3>' +
    '<div class="share-actions"><button type="button" class="secondary" data-rapport-files-refresh="' + esc(report.id) + '">Dateien aktualisieren</button>' +
    (report.filesFolderId ? '<button type="button" class="secondary" data-rapport-share-folder="' + esc(report.filesFolderId) + '">Rapportordner im Share</button>' : '') + '</div></div>' +
    (state.error ? '<p role="alert">' + esc(state.error) + '</p>' :
      '<p class="muted">Alle über Rapportpunkte hochgeladenen Dateien. Diese Dateien sind für alle Benutzer im Share sichtbar.</p>' + rapportFileRows(state.files, true)) + '</section>';
}

function localRapportFiles(report) {
  return (data.sharedFiles || []).filter(file => file.rapportId === report.id).map(file => ({...file, folderId:file.folder,
    section:file.sectionLabel, topic:file.topicLabel}));
}

async function loadRapportFileOverview(id, refresh = false) {
  if (rapportBusy || rapportFilesBusy) return;
  const report = data.rapports.find(row => row.id === id && rapportReadable(row));
  if (!report) return;
  if (!refresh && rapportFilesOverviewId === id && !rapportSelected) { rapportFilesOverviewId = ''; render(); return; }
  rapportSelected = ''; rapportPresenting = false; rapportFilesOverviewId = id;
  rapportFilesOverviews[id] = {loading:true, files:[], error:''}; render();
  try {
    const result = serverMode ? await sharedRequest('/api/rapports/?id=' + encodeURIComponent(id) + '&files=1') : {report,files:localRapportFiles(report)};
    data.rapports = data.rapports.map(row => row.id === id ? result.report : row);
    rapportFilesOverviews[id] = {loading:false,files:result.files,error:''};
  } catch (error) { rapportFilesOverviews[id] = {loading:false,files:[],error:error.message}; }
  if (!rapportSelected && section === 'rapports') render();
}

function localRapportPointFolder(point, report) {
  const folders = data.sharedFolders ??= [];
  const ensure = (key, parent, label) => {
    const existing = folders.find(folder => folder.systemKey === key);
    if (existing) return existing.id;
    const base = label.normalize('NFC').replace(/[\\/]/g,' – ').replace(/\p{C}/gu,'').trim().slice(0,160) || 'Abschnitt';
    const reusable = folders.find(row => row.parent === parent && row.name.toLocaleLowerCase() === base.toLocaleLowerCase() && !row.systemKey);
    if (reusable) { reusable.systemKey = key; return reusable.id; }
    let name = base, index = 1;
    while (folders.some(row => row.parent === parent && row.name.toLocaleLowerCase() === name.toLocaleLowerCase())) name = base.slice(0,150) + ' (' + (++index) + ')';
    const folder = {id:crypto.randomUUID(), parent, name, systemKey:key, createdAt:new Date().toISOString(), createdBy:accountKey()};
    folders.push(folder); return folder.id;
  };
  const schema = rapportSchema(report), part = schema.sections.find(row => row.id === point.section), topic = part.topics.find(row => row.id === point.topic);
  let folder = ensure('rapports','','Rapporte');
  folder = ensure('rapport:'+report.id,folder,report.date+' – '+report.title.slice(0,110)+' ['+report.id.slice(0,8)+']');
  report.filesFolderId = folder;
  folder = ensure('rapport-section:'+report.id+':'+point.section,folder,(schema.sections.indexOf(part)+1)+'. '+part.label);
  folder = ensure('rapport-owner:'+report.id+':'+point.section+':'+point.owner,folder,point.owner);
  folder = ensure('rapport-topic:'+report.id+':'+point.section+':'+point.owner+':'+point.topic,folder,topic.label);
  return ensure('rapport-point:'+point.id,folder,'Beitrag '+point.id.slice(0,8));
}

async function uploadRapportPointFiles(form) {
  if (rapportBusy || rapportFilesBusy) return;
  const dialog = form.closest('dialog'), reportId = dialog.dataset.reportId;
  const report = data.rapports.find(row => row.id === reportId && rapportReadable(row));
  const point = (data.rapportPoints[reportId] || []).find(row => row.id === form.dataset.pointId && rapportPointReadable(row));
  const input = form.querySelector('input[type=file]'), files = [...input.files];
  const error = dialog.querySelector('[data-rapport-files-error]'), progress = dialog.querySelector('[data-rapport-files-progress]');
  if (!report || !point || !files.length) return;
  error.textContent = '';
  if (files.some(file => file.size > shareDefaultLimit)) { error.textContent = 'Maximal 50 MB pro Datei. Bitte die Auswahl anpassen.'; return; }
  const controls = [...dialog.querySelectorAll('button,input')], disabled = controls.map(control => control.disabled);
  rapportBusy = rapportFilesBusy = true; controls.forEach(control => control.disabled = true);
  let uploaded = 0;
  try {
    for (const file of files) {
      progress.textContent = 'Datei ' + (uploaded+1) + ' von ' + files.length + ' wird hochgeladen: ' + file.name;
      if (serverMode) {
        const result = await sendSharedFile(file, {rapportPoint:point.id});
        applyRapportMutation({point:result.point}, reportId);
        data.rapports = data.rapports.map(row => row.id === reportId ? result.report : row);
      } else {
        const id = crypto.randomUUID();
        await missionFileStore('readwrite', store => store.put(file, 'share:'+id));
        const folder = localRapportPointFolder(point, report);
        (data.sharedFiles ??= []).push({id, folder, name:file.name, size:file.size, pointId:point.id, rapportId:reportId,
          sectionLabel:rapportSectionSchema(point.section,report).label, topicLabel:rapportTopicSchema(point.section,point.topic,report).label,
          owner:point.owner, createdAt:new Date().toISOString(), createdBy:accountKey()});
        save('Datei angehängt.', undefined, false);
      }
      uploaded++;
      delete rapportFilesOverviews[reportId];
      const updated = (data.rapportPoints[reportId] || []).find(row => row.id === point.id);
      dialog.querySelector('[data-rapport-files-list]').innerHTML = rapportFileRows(rapportPointFiles(updated));
    }
  } catch (failure) { error.textContent = failure.message + ' Noch nicht hochgeladene Dateien können erneut gesendet werden.'; }
  finally {
    rapportBusy = rapportFilesBusy = false;
    controls.forEach((control,index) => control.disabled = disabled[index]);
  }
  if (uploaded === files.length) form.reset();
  else if (uploaded && typeof DataTransfer !== 'undefined') {
    const remaining = new DataTransfer(); files.slice(uploaded).forEach(file => remaining.items.add(file)); input.files = remaining.files;
  }
  progress.textContent = uploaded + ' von ' + files.length + ' Dateien hochgeladen.';
  notice.textContent = progress.textContent;
}

async function openRapportShareFolder(folder) {
  if (rapportBusy || rapportFilesBusy) return;
  content.querySelector('[data-rapport-files-dialog]')?.close();
  rapportPresenting = false; section = 'files'; await loadSharedFiles(folder);
}
