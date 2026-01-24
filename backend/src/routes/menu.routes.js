const router = require("express").Router();
const menu = require("../modules/menu_management");

// List menu items with optional filters
router.get("/restaurants/:restaurantId/menu", async (req, res, next) => {
  try {
    const restaurantId = Number(req.params.restaurantId);

    const filters = {
      keyword: req.query.keyword,
      status: req.query.status,
      max_price: req.query.max_price,
      min_discount: req.query.min_discount,
    };

    const rows = await menu.listByRestaurant(restaurantId, filters);
    res.json(rows);
  } catch (err) {
    next(err);
  }
});

// Create menu item
router.post("/restaurants/:restaurantId/menu", async (req, res, next) => {
  try {
    const restaurantId = Number(req.params.restaurantId);
    const created = await menu.createForRestaurant(restaurantId, req.body);
    res.status(201).json(created);
  } catch (err) {
    next(err);
  }
});

// Update menu item
router.patch("/menu-items/:itemId", async (req, res, next) => {
  try {
    const itemId = Number(req.params.itemId);
    const updated = await menu.updateItem(itemId, req.body);
    res.json(updated);
  } catch (err) {
    next(err);
  }
});

// Update menu item status
router.patch("/menu-items/:itemId/status", async (req, res, next) => {
  try {
    const itemId = Number(req.params.itemId);
    const updated = await menu.updateStatus(itemId, req.body);
    res.json(updated);
  } catch (err) {
    next(err);
  }
});

// Delete menu item
router.delete("/menu-items/:itemId", async (req, res, next) => {
  try {
    const itemId = Number(req.params.itemId);
    await menu.removeItem(itemId);
    res.status(204).send();
  } catch (err) {
    next(err);
  }
});

module.exports = router;
