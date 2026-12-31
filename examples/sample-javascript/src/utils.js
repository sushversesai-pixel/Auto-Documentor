/**
 * Format an inventory item for display.
 * @param {object} item - Item entry.
 * @returns {string} Formatted label.
 */
const formatItem = (item) => {
  if (!item) {
    return 'unknown';
  }
  return `${item.sku}: ${item.quantity}`;
};

/**
 * Keep a quantity inside the allowed range.
 * @param {number} value - Raw quantity.
 * @returns {number} Clamped quantity.
 */
function clampQuantity(value) {
  return Math.max(0, Math.min(1000, Number(value) || 0));
}

function legacyFormatter(item) {
  return item ? item.sku : '';
}

module.exports = { formatItem, clampQuantity, legacyFormatter };
