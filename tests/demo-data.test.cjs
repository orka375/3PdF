const {test} = require('node:test');
const assert = require('node:assert/strict');
const data = require('../scripts/export_demo.cjs');

test('each unit has the requested ranks and headquarters has the additional specialists', () => {
  assert.equal(data.people.length, 82);
  assert.equal(new Set(data.people.map(person => person.name)).size, 82);
  for (const unit of ['Kdo Z', 'Ambos', 'Bivio', 'Canale']) {
    const people = data.people.filter(person => person.unit === unit);
    for (const [rank, count] of [['Lt', 1], ['Wm', 4], ['Sdt', 15], ['Hptfw', unit === 'Kdo Z' ? 1 : 0], ['Four', unit === 'Kdo Z' ? 1 : 0]])
      assert.equal(people.filter(person => person.rank === rank).length, count);
    assert.ok(people.every(person => data.companyConfig.statusOptions.some(status => status.name === person.location)));
  }
});

test('fleet composition and crew references match the requested test units', () => {
  assert.equal(data.vehicles.length, 21);
  assert.deepEqual(data.vehicles.filter(vehicle => vehicle.unit === 'Kdo Z').map(vehicle => vehicle.type).sort(), ['Duro', 'Duro', 'Fis Duro', 'Fis Pz', 'G-Klasse', 'G-Klasse']);
  for (const unit of ['Ambos', 'Bivio', 'Canale']) {
    const fleet = data.vehicles.filter(vehicle => vehicle.unit === unit);
    assert.equal(fleet.length, 5);
    assert.ok(fleet.every(vehicle => vehicle.type === 'Eagle III'));
  }
  for (const vehicle of data.vehicles) {
    for (const key of ['driver', 'commander']) assert.ok(data.people.some(person => person.id === vehicle[key] && person.unit === vehicle.unit));
    for (const key of ['tank', 'ammunition', 'material']) assert.ok(vehicle[key] >= 0 && vehicle[key] <= 100);
  }
});
