/**
 * Inventory storage with quantity tracking.
 */
class Inventory {
  /**
   * Create an inventory.
   * @param {string} name - Inventory name.
   */
  constructor(name) {
    this.name = name;
    this.items = new Map();
  }

  /**
   * Add or update an item.
   * @param {string} sku - Stock keeping unit.
   * @param {number} quantity - Quantity to store.
   */
  add(sku, quantity) {
    this.items.set(sku, quantity);
  }

  get(sku) {
    return this.items.get(sku) || null;
  }

  remove(sku) {
    return this.items.delete(sku);
  }

  list() {
    return Array.from(this.items.entries());
  }
}

module.exports = { Inventory };
