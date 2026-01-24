const app = require("./app");

const port = Number(process.env.PORT || 3001);

const server = app.listen(port, "0.0.0.0", () => {
  console.log(`API listening on http://localhost:${port}`);
});

server.on("error", (err) => {
  console.error("Server listen error:", err);
});

process.on("unhandledRejection", (reason) => {
  console.error("Unhandled rejection:", reason);
});

process.on("uncaughtException", (err) => {
  console.error("Uncaught exception:", err);
});
