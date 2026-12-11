// Use the same generator for the guest workspace and local PostgreSQL test data.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '..', '3PdF-Grundgeruest.html'), 'utf8');
const source = html.slice(html.indexOf('const defaults ='), html.indexOf('let data ='));
const context = vm.createContext({structuredClone, units:['Kdo Z', 'Ambos', 'Bivio', 'Canale'],
  initialLessons:Array.from({length:5}, (_, index) => ({id:String(index), title:'Stgw ' + (index + 1), active:true})),
  zurichDate:() => new Intl.DateTimeFormat('sv-SE', {timeZone:'Europe/Zurich'}).format(new Date())});
vm.runInContext(source, context);
let sample;
if (process.argv.includes('--logistics')) {
  context.logisticsInput = JSON.parse(fs.readFileSync(0, 'utf8'));
  sample = vm.runInContext('logisticsInput.map(row => ({unit:row.unit,...logisticsSample(row.unit,row.people,row.fleet,row.equipment,row.goods)}))', context);
} else sample = vm.runInContext('guestData()', context);
if (require.main === module) process.stdout.write(JSON.stringify(sample));
else module.exports = JSON.parse(JSON.stringify(sample));
