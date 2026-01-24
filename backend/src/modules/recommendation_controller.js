const pool = require("../db/pool");

/**
 * Convert input to an integer (truncated) or return null if invalid.
 * @param {any} v
 * @returns {number|null}
 */
function toIntOrNull(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return Math.trunc(n);
}

/**
 * Normalize algorithm name.
 * @param {any} v
 * @returns {string}
 */
function normalizeAlgorithm(v) {
  if (v === undefined || v === null) return "hybrid";
  return String(v).trim().toLowerCase();
}

/**
 * Insert one recommendation event into recommendation_log.
 * Schema expectation:
 *   recommendation_log(user_id INT, recommended_items JSON, algorithm_used VARCHAR, created_at TIMESTAMP ...)
 *
 * @param {number} userId
 * @param {number[]} recommendedItemIds
 * @param {string} algorithmUsed
 * @returns {Promise<void>}
 */
async function writeRecommendationLog(userId, recommendedItemIds, algorithmUsed) {
  const uid = toIntOrNull(userId);
  if (!uid || uid <= 0) throw new Error("invalid userId");

  const algo = String(algorithmUsed || "unknown").trim() || "unknown";

  const ids = Array.isArray(recommendedItemIds) ? recommendedItemIds : [];
  const normalized = ids
    .map((x) => Number(x))
    .filter((n) => Number.isFinite(n) && n > 0);

  // Store item IDs as JSON array string, e.g. "[1,2,3]"
  const recommendedItemsJson = JSON.stringify(normalized);

  await pool.query(
    "INSERT INTO recommendation_log (user_id, recommended_items, algorithm_used) VALUES (?, ?, ?)",
    [uid, recommendedItemsJson, algo]
  );
}

/**
 * Local fallback recommender.
 * Ranking strategy: higher discount first, then lower price, then stable by item_id.
 *
 * @param {number} userId
 * @param {number} restaurantId
 * @param {string} algorithm
 * @param {number} limit
 * @returns {Promise<Array<{item_id:number, restaurant_id:number, name:string, description:string, price:number, status:string, discount:number}>>}
 */
async function recommendLocalFallback(userId, restaurantId, algorithm, limit) {
  const uid = toIntOrNull(userId);
  const rid = toIntOrNull(restaurantId);
  const lim = toIntOrNull(limit) ?? 5;

  if (!uid || uid <= 0) throw new Error("invalid userId");
  if (!rid || rid <= 0) throw new Error("invalid restaurant_id");
  if (lim <= 0 || lim > 50) throw new Error("invalid limit");

  const [items] = await pool.query(
    `
    SELECT item_id, restaurant_id, name, description, price, status, discount
    FROM menu_item
    WHERE restaurant_id = ? AND status = 'available'
    ORDER BY discount DESC, price ASC, item_id ASC
    LIMIT ?
    `,
    [rid, lim]
  );

  const ids = items.map((x) => x.item_id);
  await writeRecommendationLog(uid, ids, algorithm);

  return items;
}

module.exports = {
  normalizeAlgorithm,
  recommendLocalFallback,
  writeRecommendationLog,
};
