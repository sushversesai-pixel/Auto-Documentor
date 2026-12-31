const { Inventory } = require('../src/inventory');

test('adds and reads items', () => {
  const inventory = new Inventory('test');
  inventory.add('A1', 5);
  expect(inventory.get('A1')).toBe(5);
});
