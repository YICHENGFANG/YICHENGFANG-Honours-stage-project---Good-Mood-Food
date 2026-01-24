const router = require("express").Router();
const pool = require("../db/pool");

/**
 * Health check endpoint.
 * This route verifies that the application
 * can successfully connect to the MySQL database.
 */
router.get("/", async (req, res) => {
  const [rows] = await pool.query("SELECT 1 AS ok");
  res.json({ ok: true, db: rows[0].ok });
});

module.exports = router;
