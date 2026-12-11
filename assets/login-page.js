(() => {
  const choices = JSON.parse(document.querySelector('#login-choices').textContent);
  const dialog = document.querySelector('#password-dialog');
  const password = dialog.querySelector('[name=password]');
  const selected = dialog.querySelector('[name=choice]');
  for (const button of document.querySelectorAll('[data-login-choice]')) {
    const choice = choices.find(item => item.key === button.dataset.loginChoice);
    const preview = button.querySelector('[data-login-preview]');
    try { preview.innerHTML = loginSymbols.render(choice); }
    catch { preview.textContent = choice.key; }
    button.addEventListener('click',() => {
      selected.value = choice.key;
      document.querySelector('#password-title').textContent = choice.key + ' · Anmelden';
      password.value = '';
      dialog.querySelector('[data-login-error]').textContent = '';
      dialog.showModal();
      password.focus();
    });
  }
  document.querySelector('[data-password-cancel]').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('close',()=>{ password.value = ''; });
  if (dialog.dataset.selected) {
    selected.value = dialog.dataset.selected;
    document.querySelector('#password-title').textContent = dialog.dataset.selected + ' · Anmelden';
    dialog.showModal();
    password.focus();
  }
})();
