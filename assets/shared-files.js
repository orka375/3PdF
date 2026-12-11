// Shared server library. Guest/local previews use their separate browser store.
let shareFolder = '', shareSnapshot = null, shareLoading = false, shareBusy = false;
let shareError = '', shareQuery = '', shareLoadSequence = 0;
const shareDefaultLimit = 50 * 1024 * 1024;

function shareSize(size) {
  return size < 1024 ? size + ' B' : size < 1024 * 1024 ? (size / 1024).toFixed(1) + ' KB' : (size / 1024 / 1024).toFixed(1) + ' MB';
}

function shareLocalSnapshot(folder) {
  const folders = data.sharedFolders || [], files = data.sharedFiles || [];
  let current = folders.find(row => row.id === folder);
  if (folder && !current) throw new Error('Ordner nicht gefunden. Bitte die Hauptablage öffnen.');
  const path = [];
  while (current) { path.unshift({id:current.id, name:current.name}); current = folders.find(row => row.id === current.parent); }
  return {folder, path, folders:folders.filter(row => row.parent === folder), files:files.filter(row => row.folder === folder),
    canDelete:view === 'admin', maxFileBytes:shareDefaultLimit};
}

function shareRows() {
  if (!shareSnapshot) return '';
  const query = shareQuery.toLocaleLowerCase('de-CH');
  const matches = row => row.name.toLocaleLowerCase('de-CH').includes(query);
  const sort = (a,b) => a.name.localeCompare(b.name, 'de', {numeric:true, sensitivity:'base'});
  const folders = shareSnapshot.folders.filter(matches).slice().sort(sort);
  const files = shareSnapshot.files.filter(matches).slice().sort(sort);
  const remove = (row, kind) => (shareSnapshot.canDelete || (kind === 'file' && row.canDelete)) ? '<button type="button" class="secondary" data-share-delete="' + kind +
    '" data-share-id="' + esc(row.id) + '" aria-label="' + esc(row.name) + ' löschen" title="Löschen">🗑</button>' : '';
  const details = row => '<td>' + esc(row.createdBy) + '</td><td>' + esc(new Date(row.createdAt).toLocaleString('de-CH')) + '</td>';
  const rows = folders.map(row => '<tr><td><button type="button" class="share-folder" data-share-open="' + esc(row.id) + '">' +
    '<span aria-hidden="true">📁</span> ' + esc(row.name) + '</button><small>Ordner</small></td><td>–</td>' + details(row) + '<td>' + uiIcon('＋','Dateien in '+row.name+' hochladen','data-share-row-upload="'+esc(row.id)+'"') + remove(row,'folder') + '</td></tr>').join('') +
    files.map(row => '<tr><td><strong>' + esc(row.name) + '</strong><small>Datei</small></td><td>' + shareSize(row.size) + '</td>' + details(row) +
      '<td><div class="share-actions">' + (serverMode ? '<a class="secondary" href="/api/files/' + encodeURIComponent(row.id) + '/download/" download title="Herunterladen" aria-label="Datei herunterladen">⇩</a>' :
      '<button type="button" class="secondary" data-share-download="' + esc(row.id) + '" title="Herunterladen" aria-label="Datei herunterladen">⇩</button>') + remove(row,'file') + '</div></td></tr>').join('');
  return '<div class="table-scroll" tabindex="0" aria-label="Gemeinsame Dateien und Ordner"><table class="share-table"><thead><tr>' +
    '<th scope="col">Name</th><th scope="col">Grösse</th><th scope="col">Erstellt von</th><th scope="col">Datum</th><th scope="col">Aktionen</th>' +
    '</tr></thead><tbody>' + rows + '</tbody></table></div>' + (!rows ? '<p class="muted share-empty">' +
      (query ? 'Keine passenden Dateien oder Ordner.' : 'Dieser Ordner ist noch leer. Lade Dateien hoch oder erstelle einen Unterordner.') + '</p>' : '');
}

function sharedFilesPage() {
  const snapshot=shareSnapshot, disabled=shareBusy || shareLoading || !snapshot ? ' disabled' : '';
  return '<section data-share-area><div class="share-heading"><h2>Dateien</h2>' + uiIcon('↻','Aktualisieren','data-share-refresh') + '</div>' +
    '<nav class="share-path" aria-label="Aktueller Ordnerpfad"><button type="button" data-share-open="">⌂ Alle Dateien</button>' +
    (snapshot?.path || []).map((row,index,rows)=>'<span aria-hidden="true">/</span><button type="button" data-share-open="'+esc(row.id)+'"'+(index===rows.length-1?' aria-current="location"':'')+'>'+esc(row.name)+'</button>').join('')+'</nav>'+
    '<p data-share-error role="alert">'+esc(shareError)+'</p><p data-share-progress role="status">'+(shareLoading?'Wird geladen …':'')+'</p>'+
    '<div class="share-compact-tools">'+uiIcon('📁＋','Neuer Ordner','data-share-new-folder'+disabled)+uiIcon('＋','Dateien in aktuellen Ordner hochladen','data-share-row-upload="'+esc(shareFolder)+'"'+disabled)+'</div>'+
    '<div data-share-list>'+shareRows()+'</div>'+
    '<dialog data-share-folder-dialog><form class="form" data-share-create><label>Ordnername<input name="name" required maxlength="160"></label><button class="primary">✓</button><button type="button" data-share-dialog-close>×</button></form></dialog>'+
    '<dialog data-share-upload-dialog><form class="form share-drop" data-share-upload><label>Dateien<input name="files" type="file" multiple required></label><small>Maximal '+shareSize(snapshot?.maxFileBytes || shareDefaultLimit)+' pro Datei.</small><button class="primary">⇧</button><button type="button" data-share-dialog-close>×</button></form></dialog></section>';
}

async function loadSharedFiles(folder = shareFolder) {
  if (shareBusy) return;
  const sequence = ++shareLoadSequence;
  shareFolder = folder; shareQuery = ''; shareSnapshot = null; shareError = ''; shareLoading = true;
  if (section === 'files') render();
  try {
    const snapshot = serverMode ? await sharedRequest('/api/files/?folder=' + encodeURIComponent(folder)) : shareLocalSnapshot(folder);
    if (sequence === shareLoadSequence) shareSnapshot = snapshot;
  } catch (error) { if (sequence === shareLoadSequence) shareError = error.message; }
  finally {
    if (sequence === shareLoadSequence) { shareLoading = false; if (section === 'files') render(); }
  }
}

function shareSetBusy(busy, message = '') {
  shareBusy = busy;
  content.querySelector('[data-share-area]')?.setAttribute('aria-busy', String(busy));
  content.querySelectorAll('[data-share-area] button, [data-share-area] input').forEach(control => { control.disabled = busy; });
  const progress = content.querySelector('[data-share-progress]');
  if (progress) progress.textContent = message;
}

function shareShowError(message) {
  shareError = message;
  const element = content.querySelector('[data-share-error]');
  if (element) element.textContent = message;
}

async function createSharedFolder(form) {
  if (shareBusy || shareLoading || !shareSnapshot) return;
  const name = String(new FormData(form).get('name') || '').normalize('NFC').trim();
  if (!name || name.length > 160 || /[\\/\p{C}]/u.test(name) || ['.','..'].includes(name)) {
    shareShowError('Bitte einen gültigen Ordnernamen eingeben (maximal 160 Zeichen, keine Pfad- oder Steuerzeichen).'); return;
  }
  shareSetBusy(true, 'Ordner wird erstellt …'); shareShowError('');
  try {
    if (serverMode) await sharedRequest('/api/files/', 'POST', {action:'create_folder', folder:shareFolder, name});
    else {
      if (shareSnapshot.path.length >= 30) throw new Error('Maximal 30 Ordnerebenen sind zulässig.');
      if (shareSnapshot.folders.some(row => row.name.toLocaleLowerCase() === name.toLocaleLowerCase())) throw new Error('Dieser Ordnername ist hier bereits vorhanden.');
      (data.sharedFolders ??= []).push({id:crypto.randomUUID(), parent:shareFolder, name, createdAt:new Date().toISOString(), createdBy:accountKey()});
      save('Ordner erstellt.', undefined, false);
    }
    shareSetBusy(false); await loadSharedFiles(); notice.textContent = 'Ordner erstellt.';
  } catch (error) { shareShowError(error.message); }
  finally { shareSetBusy(false); }
}

async function uploadSharedFiles(files, form) {
  if (shareBusy || shareLoading || !shareSnapshot || !files.length) return;
  const targetFolder = form?.dataset.uploadFolder ?? shareFolder;
  const limit = shareSnapshot.maxFileBytes;
  if (files.some(file => file.size > limit)) { shareShowError('Maximal ' + shareSize(limit) + ' pro Datei. Bitte die Auswahl anpassen.'); return; }
  shareSetBusy(true); shareShowError('');
  let uploaded = 0, errorMessage = '';
  try {
    for (const file of files) {
      shareSetBusy(true, 'Datei ' + (uploaded + 1) + ' von ' + files.length + ' wird hochgeladen: ' + file.name);
      if (serverMode) {
        await sendSharedFile(file, {folder:targetFolder});
      } else {
        const id = crypto.randomUUID();
        await missionFileStore('readwrite', store => store.put(file, 'share:' + id));
        (data.sharedFiles ??= []).push({id, folder:targetFolder, name:file.name, size:file.size, createdAt:new Date().toISOString(), createdBy:accountKey()});
        save('Datei hochgeladen.', undefined, false);
      }
      uploaded++;
    }
  } catch (error) { errorMessage = error.message; }
  finally { shareSetBusy(false); }
  if (uploaded) {
    // Refresh only the listing: keep unsuccessful files available for retry.
    try {
      shareSnapshot = serverMode ? await sharedRequest('/api/files/?folder=' + encodeURIComponent(shareFolder)) : shareLocalSnapshot(shareFolder);
      const list = content.querySelector('[data-share-list]'); if (list) list.innerHTML = shareRows();
    } catch (error) { errorMessage = [errorMessage, error.message].filter(Boolean).join(' '); }
  }
  if (form) {
    if (uploaded === files.length) { form.reset(); form.closest('dialog')?.close(); }
    else if (uploaded) {
      // Remove completed uploads from the selection to avoid duplicating them on retry.
      const input = form.querySelector('input[type=file]');
      if (input && typeof DataTransfer !== 'undefined') {
        const remaining = new DataTransfer(); files.slice(uploaded).forEach(file => remaining.items.add(file)); input.files = remaining.files;
      }
    }
  }
  shareShowError(errorMessage ? uploaded + ' von ' + files.length + ' Dateien hochgeladen. ' + errorMessage : '');
  notice.textContent = uploaded + ' von ' + files.length + ' Dateien hochgeladen.';
}

async function deleteSharedEntry(kind, id) {
  if (shareBusy || !shareSnapshot) return;
  const row = (kind === 'file' ? shareSnapshot.files : shareSnapshot.folders).find(row => row.id === id);
  if (!row || !(shareSnapshot.canDelete || (kind === 'file' && row.canDelete)) || !window.confirm('«' + row.name + '» für alle Benutzer endgültig löschen?')) return;
  shareSetBusy(true, 'Wird gelöscht …'); shareShowError('');
  try {
    if (serverMode) await sharedRequest('/api/files/', 'POST', {action:'delete_' + kind, id});
    else if (kind === 'folder') {
      if ((data.sharedFolders || []).some(item => item.parent === id) || (data.sharedFiles || []).some(item => item.folder === id)) throw new Error('Nur leere Ordner können gelöscht werden.');
      data.sharedFolders = data.sharedFolders.filter(item => item.id !== id);
    } else {
      await missionFileStore('readwrite', store => store.delete('share:' + id));
      data.sharedFiles = data.sharedFiles.filter(item => item.id !== id);
    }
    if (!serverMode) save('Gelöscht.', undefined, false);
    shareSetBusy(false); await loadSharedFiles(); notice.textContent = 'Für alle Benutzer gelöscht.';
  } catch (error) { shareShowError(error.message); }
  finally { shareSetBusy(false); }
}

async function downloadLocalSharedFile(id) {
  const file = shareSnapshot?.files.find(row => row.id === id);
  return downloadLocalLibraryFile(file);
}

async function sendSharedFile(file, {folder = '', rapportPoint = ''} = {}) {
  const fields = new FormData(); fields.append('folder', folder); fields.append('file', file);
  if (rapportPoint) fields.append('rapportPoint', rapportPoint);
  const token = document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.slice(10) || '';
  const response = await fetch('/api/files/', {method:'POST', headers:{'X-CSRFToken':token}, body:fields});
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.error || 'Upload fehlgeschlagen (' + response.status + ').');
  }
  return response.json();
}

async function downloadLocalLibraryFile(file) {
  if (!file) return;
  try {
    const blob = await missionFileStore('readonly', store => store.get('share:' + file.id));
    if (!blob) throw new Error('Datei ist im Browserspeicher nicht mehr verfügbar.');
    const link = document.createElement('a'); link.href = URL.createObjectURL(blob); link.download = file.name;
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  } catch (error) { shareShowError(error.message); }
}

function installSharedFileHandlers() {
  content.addEventListener('input', event => {
    if (!event.target.hasAttribute('data-share-search')) return;
    shareQuery = event.target.value;
    const list = content.querySelector('[data-share-list]'); if (list) list.innerHTML = shareRows();
  });
  content.addEventListener('dragover', event => {
    const form = event.target.closest('[data-share-upload]');
    if (!form) return;
    event.preventDefault();
    if (!shareBusy && !shareLoading && shareSnapshot) { event.dataTransfer.dropEffect = 'copy'; form.setAttribute('data-dragging', ''); }
  });
  content.addEventListener('dragleave', event => {
    const form = event.target.closest('[data-share-upload]');
    if (form && !form.contains(event.relatedTarget)) form.removeAttribute('data-dragging');
  });
  content.addEventListener('drop', async event => {
    const form = event.target.closest('[data-share-upload]');
    if (!form) return;
    event.preventDefault(); form.removeAttribute('data-dragging');
    if (shareBusy || shareLoading || !shareSnapshot) return;
    const input = form.querySelector('input[type=file]');
    input.files = event.dataTransfer.files;
    await uploadSharedFiles([...event.dataTransfer.files], form);
  });
}
