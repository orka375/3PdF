/* The same symbol appearance is used on the login page and in its admin editor. */
globalThis.loginSymbols = (() => {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  function defaults() {
    return ['Kdo Z','Ambos','Bivio','Canale','Kp Kdt','Admin'].map((key,index) => ({key,symbol:'svg:recon',affiliation:'3',
      echelon:key === 'Kp Kdt' ? '15' : '14',leftNumber:index < 4 ? String(index+1) : '',rightNumber:'',userId:null}));
  }
  function render(choice) {
    if (choice.key === 'Admin') return '<svg viewBox="0 0 180 115" role="img" aria-label="Administration"><rect x="47" y="20" width="86" height="70" rx="8" fill="#e8f2ef" stroke="#076858" stroke-width="3"/><text x="90" y="64" text-anchor="middle" font-family="system-ui" font-size="30" fill="#10342f">A</text></svg>';
    const hierarchy = {'00':'','11':'●','12':'●●','13':'●●','14':'●●●','15':'Ⅰ','16':'Ⅱ','17':'Ⅲ','18':'X','21':'XX','22':'XXX','23':'XXXX'};
    const entry = signatureLibrary.catalogue.symbols[choice.symbol] || signatureLibrary.catalogue.symbols['svg:formation'];
    const values = {...choice.values,affiliation:({'1':'unknown','3':'friend','4':'neutral','6':'hostile'})[choice.affiliation] || 'friend',
      C:hierarchy[choice.echelon] ?? '●●●',G:choice.leftNumber || '',L:choice.rightNumber || '',size:'88'};
    return signatureLibrary.render(entry,values).svg;
  }

  const echelons = [['00','Ohne'],['11','Trupp'],['12','Gruppe'],['13','Sektion'],['14','Zug'],['15','Kompanie'],['16','Bataillon'],['17','Regiment'],['18','Brigade'],['21','Division'],['22','Korps'],['23','Armee']];
  function settingsHtml(choices,users,guest) {
    const symbols = Object.values(signatureLibrary.catalogue.symbols).filter(item => item.renderer === 'formation-svg');
    const select = (name,options,value) => '<select name="' + name + '">' + options.map(([id,label]) =>
      '<option value="' + escape(id) + '"' + (String(value ?? '') === String(id) ? ' selected' : '') + '>' + escape(label) + '</option>').join('') + '</select>';
    return '<h2>Login-Symbole</h2><p>Gestalte die Zug- und Kompaniesymbole der Anmeldeseite. Die Nummern erscheinen links und rechts unter dem Symbol.' +
      (guest ? ' Änderungen gelten für die Gastvorschau in diesem Browser.' : ' Änderungen gelten für die gemeinsame Anmeldeseite.') + '</p>' +
      '<form class="login-symbol-form" data-login-symbols><div class="login-symbol-grid">' + choices.map((choice,index) => {
        const name = key => 'login-' + index + '-' + key;
        const appearance = choice.key === 'Admin' ? '' :
          '<label>Grundsymbol' + select(name('symbol'),symbols.map(item => [item.id,item.label]),choice.symbol) + '</label>' +
          '<label>Zugehörigkeit' + select(name('affiliation'),[['3','Freund'],['6','Gegner'],['4','Neutral'],['1','Unbekannt']],choice.affiliation) + '</label>' +
          '<label>Hierarchiestufe' + select(name('echelon'),echelons,choice.echelon) + '</label>' +
          '<label>Nummer links unten<input name="' + name('leftNumber') + '" value="' + escape(choice.leftNumber) + '" maxlength="12" inputmode="numeric"></label>' +
          '<label>Nummer rechts unten<input name="' + name('rightNumber') + '" value="' + escape(choice.rightNumber) + '" maxlength="12" inputmode="numeric"></label>' + extraFields(choice,index,select);
        return '<fieldset class="login-symbol-card"><legend>' + escape(choice.key) + '</legend><div class="login-symbol-preview" data-login-admin-preview="' + index + '"></div>' + appearance +
          (guest ? '' : '<label>Benutzerkonto' + select(name('userId'),[['','Automatisch: erstes aktives Konto dieser Rolle'],...users.filter(user => user.key === choice.key).map(user => [user.id,user.username])],choice.userId) + '</label>') + '</fieldset>';
      }).join('') + '</div><button class="primary" type="submit">Login-Symbole speichern</button></form>';
  }
  function extraFields(choice,index,select) {
    const entry=signatureLibrary.catalogue.symbols[choice.symbol] || signatureLibrary.catalogue.symbols['svg:formation'];
    const fields=signatureLibrary.catalogue.fields;
    return '<details><summary>Weitere Angaben aus Kapitel 2.1.1</summary>' + entry.fields.filter(key => !['affiliation','C','G','L','size'].includes(key)).map(key => {
      const field=fields[key],name='login-' + index + '-value-' + key,value=choice.values?.[key] ?? entry.defaults[key] ?? '';
      const input=field.options ? select(name,field.options,value) : '<input name="' + name + '" value="' + escape(value) + '" maxlength="' + (field.maxLength || 100) + '">';
      return '<label>' + escape(field.label) + input + '</label>';
    }).join('') + '</details>';
  }
  function readSettings(form,choices) {
    const fields = new FormData(form);
    return choices.map((choice,index) => {
      const updated = {...choice,values:{...choice.values}};
      for (const key of ['symbol','affiliation','echelon','leftNumber','rightNumber','userId']) {
        const value = fields.get('login-' + index + '-' + key);
        if (value !== null) updated[key] = key === 'userId' ? value === '' ? null : Number(value) : String(value).trim();
      }
      const entry=signatureLibrary.catalogue.symbols[updated.symbol] || signatureLibrary.catalogue.symbols['svg:formation'];
      for (const key of entry.fields) {
        const value=fields.get('login-' + index + '-value-' + key);
        if (value !== null) updated.values[key]=String(value).trim();
      }
      return updated;
    });
  }
  function updatePreviews(form,choices) {
    if (!form) return;
    choices.forEach((choice,index) => {
      const control=form.elements.namedItem('login-' + index + '-symbol');
      if (!control) return;
      const previous=control.dataset.previousSymbol || choice.symbol;
      if (control.value !== previous) {
        const art=form.elements.namedItem('login-' + index + '-value-A');
        if (art) art.value=signatureLibrary.catalogue.symbols[control.value]?.defaults.A || 'none';
      }
      control.dataset.previousSymbol=control.value;
    });
    const current = readSettings(form,choices);
    for (const preview of form.querySelectorAll('[data-login-admin-preview]')) {
      try { preview.innerHTML = render(current[Number(preview.dataset.loginAdminPreview)]); }
      catch { preview.textContent = 'Symbolvorschau konnte nicht geladen werden.'; }
    }
  }
  return {defaults,render,settingsHtml,readSettings,updatePreviews};
})();
