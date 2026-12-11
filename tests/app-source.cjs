// Execute the same local script dependencies as the browser, in document order.
const fs = require('node:fs');
const path = require('node:path');
module.exports = html => 'document.addEventListener ||= (() => {});\n' + [...html.matchAll(/<script(?: src="(assets\/[^\"]+)")?>([\s\S]*?)<\/script>/g)]
  .map(match => match[1] ? fs.readFileSync(path.join(__dirname, '..', match[1]), 'utf8') : match[2])
  .join('\n').replace('startWorkspace();', '');
