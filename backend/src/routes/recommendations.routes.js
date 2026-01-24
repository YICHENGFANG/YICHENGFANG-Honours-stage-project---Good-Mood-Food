const router = require("express").Router();
const axios = require("axios");
const pool = require("../db/pool");
const rec = require("../modules/recommendation_controller");

const PY_RECO_URL = process.env.PY_RECO_URL || "http://127.0.0.1:8000";

function toInt(value) {
  const n = Number(value);
  return Number.isFinite(n) ? Math.trunc(n) : NaN;
}

function clampInt(value, min, max, fallback) {
  const n = toInt(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

/**
 * GET /users/:userId/recommendations?restaurant_id=1&algorithm=baseline|hybrid&limit=5
 */
router.get("/:userId/recommendations", async (req, res, next) => {
  try {
    const userId = toInt(req.params.userId);
    const restaurantId = toInt(req.query.restaurant_id);
    const algorithm = rec.normalizeAlgorithm(req.query.algorithm);
    const limit = clampInt(req.query.limit, 1, 50, 5);

    // Validate required parameters
    if (!Number.isFinite(userId) || userId <= 0) {
      return res.status(400).json({ error: { message: "user_id is required" } });
    }
    if (!Number.isFinite(restaurantId) || restaurantId <= 0) {
      return res.status(400).json({ error: { message: "restaurant_id is required" } });
    }

    // Baseline recommendation: use local fallback strategy
    if (algorithm === "baseline") {
      const items = await rec.recommendLocalFallback(userId, restaurantId, "baseline", limit);

      return res.json({
        user_id: userId,
        restaurant_id: restaurantId,
        algorithm_used: "baseline",
        items,
      });
    }

    // Hybrid recommendation: prefer Python service, fallback to baseline on failure
    if (algorithm === "hybrid") {
      let ids = [];
      let algorithmUsed = "hybrid";

      try {
        const py = await axios.post(
          `${PY_RECO_URL}/recommend`,
          { user_id: userId, restaurant_id: restaurantId, limit, algorithm: "hybrid" },
          { timeout: 3000 }
        );

        // Extract ranked item IDs returned by Python service
        ids = Array.isArray(py.data?.recommended_item_ids) ? py.data.recommended_item_ids : [];
        ids = ids.map((x) => Number(x)).filter((x) => Number.isFinite(x));
      } catch (e) {
        // Fallback strategy: reuse local baseline recommender
        algorithmUsed = "hybrid_fallback";

        const fallbackItems = await rec.recommendLocalFallback(userId, restaurantId, "baseline", limit);
        const fallbackIds = fallbackItems.map((x) => Number(x.item_id)).filter((x) => Number.isFinite(x));

        // Persist fallback recommendation event (logging failures must not break API response)
        try {
          await rec.writeRecommendationLog(userId, fallbackIds, algorithmUsed);
        } catch (_) {
          // Intentionally ignore logging errors to keep the endpoint resilient
        }

        return res.json({
          user_id: userId,
          restaurant_id: restaurantId,
          algorithm_used: algorithmUsed,
          items: fallbackItems,
        });
      }

      // Handle empty recommendation result from Python
      if (ids.length === 0) {
        try {
          await rec.writeRecommendationLog(userId, [], algorithmUsed);
        } catch (_) {
          // Intentionally ignore logging errors to keep the endpoint resilient
        }

        return res.json({
          user_id: userId,
          restaurant_id: restaurantId,
          algorithm_used: algorithmUsed,
          items: [],
        });
      }

      // Fetch item details from DB and keep Python ranking order
      const [rows] = await pool.query(
        `
        SELECT item_id, restaurant_id, name, description, price, status, discount
        FROM menu_item
        WHERE restaurant_id = ?
          AND status = 'available'
          AND item_id IN (?)
        `,
        [restaurantId, ids]
      );

      // Preserve ranking order from Python recommendation output
      const byId = new Map(rows.map((r) => [Number(r.item_id), r]));
      const items = ids.map((id) => byId.get(Number(id))).filter(Boolean);

      // Persist hybrid recommendation event (logging failures must not break API response)
      try {
        await rec.writeRecommendationLog(userId, ids, algorithmUsed);
      } catch (_) {
        // Intentionally ignore logging errors to keep the endpoint resilient
      }

      return res.json({
        user_id: userId,
        restaurant_id: restaurantId,
        algorithm_used: algorithmUsed,
        items,
      });
    }

    // Reject unsupported recommendation algorithms
    return res.status(400).json({ error: { message: "Unsupported algorithm" } });
  } catch (err) {
    next(err);
  }
});

module.exports = router;
