const pool = require("../db/pool");

function toNumber(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return n;
}

function normalizeStatus(v) {
  if (v === undefined || v === null) return "";
  return String(v).trim().toLowerCase();
}

async function createOrder(body) {
  const userId = toNumber(body.user_id);
  const restaurantId = toNumber(body.restaurant_id);

  if (!userId || userId <= 0) throw new Error("user_id is required");
  if (!restaurantId || restaurantId <= 0) throw new Error("restaurant_id is required");

  const [r] = await pool.query(
    "INSERT INTO orders (user_id, restaurant_id, total_price, order_time, status) VALUES (?, ?, 0, NOW(), 'pending')",
    [userId, restaurantId]
  );

  const [rows] = await pool.query(
    "SELECT order_id, user_id, restaurant_id, total_price, order_time, status FROM orders WHERE order_id = ?",
    [r.insertId]
  );

  return rows[0];
}

async function addOrderItem(orderId, body) {
  if (!Number.isInteger(orderId) || orderId <= 0) throw new Error("invalid orderId");

  const itemId = toNumber(body.item_id);
  const quantity = toNumber(body.quantity);

  if (!itemId || itemId <= 0) throw new Error("item_id is required");
  if (!quantity || quantity <= 0) throw new Error("quantity is required");

  const [orderRows] = await pool.query(
    "SELECT order_id, restaurant_id, status FROM orders WHERE order_id = ?",
    [orderId]
  );
  if (!orderRows[0]) throw new Error("order not found");
  if (orderRows[0].status !== "pending") throw new Error("order is not editable");

  const [itemRows] = await pool.query(
    "SELECT item_id, restaurant_id, price, status, discount FROM menu_item WHERE item_id = ?",
    [itemId]
  );
  if (!itemRows[0]) throw new Error("menu item not found");
  if (itemRows[0].status !== "available") throw new Error("menu item is unavailable");

  if (Number(itemRows[0].restaurant_id) !== Number(orderRows[0].restaurant_id)) {
    throw new Error("item does not belong to the same restaurant");
  }

  const price = Number(itemRows[0].price);
  const discount = Number(itemRows[0].discount || 0);
  const finalUnitPrice = price * (1 - discount / 100);
  const subtotal = finalUnitPrice * Number(quantity);

  // Insert a new row, or update quantity/subtotal if the same item already exists in the order
  await pool.query(
    `
    INSERT INTO order_item (order_id, item_id, quantity, subtotal)
    VALUES (?, ?, ?, ?)
    ON DUPLICATE KEY UPDATE
      quantity = quantity + VALUES(quantity),
      subtotal = subtotal + VALUES(subtotal)
    `,
    [orderId, itemId, quantity, subtotal]
  );

  // Recalculate order total after item change
  await recalculateTotal(orderId);

  // Always return the latest row for (order_id, item_id)
  const [rows] = await pool.query(
    "SELECT order_item_id, order_id, item_id, quantity, subtotal FROM order_item WHERE order_id = ? AND item_id = ?",
    [orderId, itemId]
  );

  return rows[0];
}

async function recalculateTotal(orderId) {
  if (!Number.isInteger(orderId) || orderId <= 0) throw new Error("invalid orderId");

  await pool.query(
    `
    UPDATE orders o
    JOIN (
      SELECT order_id, COALESCE(SUM(subtotal), 0) AS total
      FROM order_item
      WHERE order_id = ?
      GROUP BY order_id
    ) t ON o.order_id = t.order_id
    SET o.total_price = t.total
    WHERE o.order_id = ?
    `,
    [orderId, orderId]
  );

  const [rows] = await pool.query(
    "SELECT order_id, user_id, restaurant_id, total_price, order_time, status FROM orders WHERE order_id = ?",
    [orderId]
  );
  if (!rows[0]) throw new Error("order not found");
  return rows[0];
}

async function getOrderDetail(orderId) {
  if (!Number.isInteger(orderId) || orderId <= 0) throw new Error("invalid orderId");

  const [orderRows] = await pool.query(
    "SELECT order_id, user_id, restaurant_id, total_price, order_time, status FROM orders WHERE order_id = ?",
    [orderId]
  );
  if (!orderRows[0]) throw new Error("order not found");

  const [itemRows] = await pool.query(
    `
    SELECT oi.order_item_id, oi.item_id, mi.name, mi.price, mi.discount, oi.quantity, oi.subtotal
    FROM order_item oi
    JOIN menu_item mi ON mi.item_id = oi.item_id
    WHERE oi.order_id = ?
    ORDER BY oi.order_item_id ASC
    `,
    [orderId]
  );

  return { order: orderRows[0], items: itemRows };
}

async function listOrdersByUser(userId) {
  if (!Number.isInteger(userId) || userId <= 0) throw new Error("invalid user_id");

  const [rows] = await pool.query(
    `
    SELECT order_id, user_id, restaurant_id, total_price, order_time, status
    FROM orders
    WHERE user_id = ?
    ORDER BY order_time DESC, order_id DESC
    `,
    [userId]
  );

  return rows;
}

async function updateOrderStatus(orderId, body) {
  if (!Number.isInteger(orderId) || orderId <= 0) throw new Error("invalid orderId");

  const status = normalizeStatus(body?.status);
  const allowed = new Set(["pending", "preparing", "delivered", "cancelled"]);
  if (!allowed.has(status)) throw new Error("invalid status");

  await pool.query("UPDATE orders SET status = ? WHERE order_id = ?", [status, orderId]);

  const [rows] = await pool.query(
    "SELECT order_id, user_id, restaurant_id, total_price, order_time, status FROM orders WHERE order_id = ?",
    [orderId]
  );
  if (!rows[0]) throw new Error("order not found");
  return rows[0];
}

module.exports = {
  createOrder,
  addOrderItem,
  recalculateTotal,
  getOrderDetail,
  listOrdersByUser,
  updateOrderStatus,
};
