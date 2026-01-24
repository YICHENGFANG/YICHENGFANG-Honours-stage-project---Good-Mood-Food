const router = require("express").Router();
const restaurants = require("../modules/restaurant_orders");

// GET /restaurants?keyword=xxx
router.get("/", async (req, res, next) => {
  try {
    const keyword = req.query.keyword ? String(req.query.keyword).trim() : null;
    const rows = await restaurants.listRestaurantsFiltered(keyword);
    res.json(rows);
  } catch (err) {
    next(err);
  }
});

// GET /restaurants/:restaurantId/orders?status=pending|preparing|delivered|cancelled
router.get("/:restaurantId/orders", async (req, res, next) => {
  try {
    const restaurantId = Number(req.params.restaurantId);
    const status = req.query.status;

    const rows = await restaurants.listOrdersByRestaurant(restaurantId, status);
    res.json(rows);
  } catch (err) {
    next(err);
  }
});

module.exports = router;
