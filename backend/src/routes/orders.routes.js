const router = require("express").Router();
const orders = require("../modules/order_management");

// Create order
router.post("/", async (req, res, next) => {
  try {
    const created = await orders.createOrder(req.body);
    res.status(201).json(created);
  } catch (err) {
    next(err);
  }
});

// Add item into order (supports upsert / quantity accumulation)
router.post("/:orderId/items", async (req, res, next) => {
  try {
    const orderId = Number(req.params.orderId);
    const created = await orders.addOrderItem(orderId, req.body);
    res.status(201).json(created);
  } catch (err) {
    next(err);
  }
});

// Get order detail (order + items)
router.get("/:orderId", async (req, res, next) => {
  try {
    const orderId = Number(req.params.orderId);
    const detail = await orders.getOrderDetail(orderId);
    res.json(detail);
  } catch (err) {
    next(err);
  }
});

// List orders by user_id
router.get("/", async (req, res, next) => {
  try {
    const userId = Number(req.query.user_id);

    if (!Number.isInteger(userId) || userId <= 0) {
      return res.status(400).json({ error: { message: "user_id is required" } });
    }

    const rows = await orders.listOrdersByUser(userId);
    res.json(rows);
  } catch (err) {
    next(err);
  }
});

// Update order status
router.patch("/:orderId/status", async (req, res, next) => {
  try {
    const orderId = Number(req.params.orderId);
    const updated = await orders.updateOrderStatus(orderId, req.body);
    res.json(updated);
  } catch (err) {
    next(err);
  }
});

module.exports = router;
