const express = require('express');
const { Inventory } = require('./src/inventory');
const { formatItem, clampQuantity } = require('./src/utils');

const app = express();
const inventory = new Inventory(process.env.INVENTORY_NAME || 'main');
const port = Number(process.env.PORT || 3000);

app.get('/items', (req, res) => {
  res.json(inventory.list());
});

app.post('/items', (req, res) => {
  res.json({ added: true });
});

app.get('/items/:sku', (req, res) => {
  res.json(formatItem(inventory.get(req.params.sku)));
});

app.delete('/items/:sku', (req, res) => {
  res.json({ deleted: inventory.remove(req.params.sku) });
});

function startServer() {
  return app.listen(port);
}

if (require.main === module) {
  startServer();
}

module.exports = { app, startServer, clampQuantity };
