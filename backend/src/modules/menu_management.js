const pool = require("../db/pool");

function toIntOrNull(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return Math.trunc(n);
}

function toNumberOrNull(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return n;
}

function toStringOrNull(v) {
  if (v === undefined || v === null) return null;
  const s = String(v).trim();
  return s.length ? s : null;
}

async function listByRestaurant(restaurantId, filters = {}) {
  const rid = toIntOrNull(restaurantId);
  if (!rid || rid <= 0) throw new Error("invalid restaurant_id");

  const conditions = ["restaurant_id = ?"];
  const params = [rid];

  const keyword = toStringOrNull(filters.keyword);
  if (keyword) {
    conditions.push("name LIKE ?");
    params.push(`%${keyword}%`);
  }

  const status = toStringOrNull(filters.status);
  if (status) {
    conditions.push("status = ?");
    params.push(status);
  }

  const maxPrice = toNumberOrNull(filters.max_price);
  if (maxPrice !== null) {
    conditions.push("price <= ?");
    params.push(maxPrice);
  }

  const minDiscount = toNumberOrNull(filters.min_discount);
  if (minDiscount !== null) {
    conditions.push("discount >= ?");
    params.push(minDiscount);
  }

  const whereSql = conditions.length
    ? `WHERE ${conditions.join(" AND ")}`
    : "";

  const [rows] = await pool.query(
    `
    SELECT item_id, restaurant_id, name, description, price, status, discount
    FROM menu_item
    ${whereSql}
    ORDER BY item_id ASC
    `,
    params
  );

  return rows;
}

async function createForRestaurant(restaurantId, body) {
  const name = toStringOrNull(body.name);
  const description = toStringOrNull(body.description) || "";
  const price = toNumberOrNull(body.price);
  const status = toStringOrNull(body.status) || "available";
  const discount = toNumberOrNull(body.discount) ?? 0;

  if (!name) throw new Error("name is required");
  if (price === null) throw new Error("price is required");

  const [r] = await pool.query(
    `
    INSERT INTO menu_item
      (restaurant_id, name, description, price, status, discount)
    VALUES (?, ?, ?, ?, ?, ?)
    `,
    [restaurantId, name, description, price, status, discount]
  );

  const [rows] = await pool.query(
    `
    SELECT item_id, restaurant_id, name, description, price, status, discount
    FROM menu_item
    WHERE item_id = ?
    `,
    [r.insertId]
  );

  return rows[0];
}

async function updateItem(itemId, body) {
  const id = toIntOrNull(itemId);
  if (!id || id <= 0) throw new Error("invalid itemId");

  const fields = [];
  const params = [];

  if (body.name !== undefined) {
    const v = toStringOrNull(body.name);
    fields.push("name = ?");
    params.push(v);
  }

  if (body.description !== undefined) {
    fields.push("description = ?");
    params.push(String(body.description || ""));
  }

  if (body.price !== undefined) {
    const v = toNumberOrNull(body.price);
    if (v === null) throw new Error("invalid price");
    fields.push("price = ?");
    params.push(v);
  }

  if (body.discount !== undefined) {
    const v = toNumberOrNull(body.discount);
    if (v === null) throw new Error("invalid discount");
    fields.push("discount = ?");
    params.push(v);
  }

  if (!fields.length) throw new Error("no updatable fields");

  params.push(id);

  await pool.query(
    `UPDATE menu_item SET ${fields.join(", ")} WHERE item_id = ?`,
    params
  );

  const [rows] = await pool.query(
    `
    SELECT item_id, restaurant_id, name, description, price, status, discount
    FROM menu_item
    WHERE item_id = ?
    `,
    [id]
  );

  return rows[0];
}

async function updateStatus(itemId, body) {
  const id = toIntOrNull(itemId);
  if (!id || id <= 0) throw new Error("invalid itemId");

  const status = toStringOrNull(body.status);
  if (!status) throw new Error("status is required");

  await pool.query(
    "UPDATE menu_item SET status = ? WHERE item_id = ?",
    [status, id]
  );

  const [rows] = await pool.query(
    `
    SELECT item_id, restaurant_id, name, description, price, status, discount
    FROM menu_item
    WHERE item_id = ?
    `,
    [id]
  );

  return rows[0];
}

async function removeItem(itemId) {
  const id = toIntOrNull(itemId);
  if (!id || id <= 0) throw new Error("invalid itemId");

  await pool.query("DELETE FROM menu_item WHERE item_id = ?", [id]);
}

module.exports = {
  listByRestaurant,
  createForRestaurant,
  updateItem,
  updateStatus,
  removeItem,
};
