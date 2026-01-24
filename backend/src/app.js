require("dotenv").config();
const express = require("express");
const cors = require("cors");

const healthRoutes = require("./routes/health.routes");
const restaurantsRoutes = require("./routes/restaurants.routes");
const menuRoutes = require("./routes/menu.routes");
const ordersRoutes = require("./routes/orders.routes");
const recommendationsRoutes = require("./routes/recommendations.routes");

/**
 * Initialize Express application.
 * Global middleware and routes are registered here.
 */
const app = express();

app.use(cors());
app.use(express.json());

/**
 * Register health check route.
 */
app.use("/health", healthRoutes);
app.use("/restaurants", restaurantsRoutes);
app.use("/", menuRoutes);
app.use("/orders", ordersRoutes);
app.use("/users", recommendationsRoutes);

module.exports = app;

// 404
app.use((req, res) => {
  res.status(404).json({ error: { message: "Not Found" } });
});

// error handler
app.use((err, req, res, next) => {
  const message = err?.message || "Internal Server Error";
  res.status(500).json({ error: { message } });
});
