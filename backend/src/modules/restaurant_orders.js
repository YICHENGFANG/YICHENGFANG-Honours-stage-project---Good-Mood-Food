const pool = require("../db/pool");

function toIntOrNull(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return Math.trunc(n);
}

function normalizeStatus(v) {
  if (v === undefined || v === null) return null;
  const s = String(v).trim().toLowerCase();
  return s.length ? s : null;
}

async function listOrdersByRestaurant(restaurantId, status) {
  const rid = toIntOrNull(restaurantId);
  if (!rid || rid <= 0) throw new Error("invalid restaurant_id");

  const st = normalizeStatus(status);
  const allowed = new Set(["pending", "preparing", "delivered", "cancelled"]);

  if (st && !allowed.has(st)) throw new Error("invalid status");

  if (st) {
    const [rows] = await pool.query(
      `
      SELECT order_id, user_id, restaurant_id, total_price, order_time, status
      FROM orders
      WHERE restaurant_id = ? AND status = ?
      ORDER BY order_time DESC, order_id DESC
      `,
      [rid, st]
    );
    return rows;
  }

  const [rows] = await pool.query(
    `
    SELECT order_id, user_id, restaurant_id, total_price, order_time, status
    FROM orders
    WHERE restaurant_id = ?
    ORDER BY order_time DESC, order_id DESC
    `,
    [rid]
  );
  return rows;
}

async function listRestaurantsFiltered(keyword) {
  const kw = keyword ? String(keyword).trim() : "";
  if (!kw) {
    const [rows] = await pool.query(
      `
      SELECT restaurant_id, name, address, rating
      FROM restaurant
      ORDER BY restaurant_id ASC
      `
    );
    return rows;
  }

  const like = `%${kw}%`;

  const [rows] = await pool.query(
    `
    SELECT restaurant_id, name, address, rating
    FROM restaurant
    WHERE name LIKE ?
    ORDER BY restaurant_id ASC
    `,
    [like]
  );

  return rows;
}

module.exports = {
  listOrdersByRestaurant,
  listRestaurantsFiltered,
};

