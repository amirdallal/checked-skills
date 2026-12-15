import { createServer } from "node:http";
import pg from "pg";
import { renderHome } from "./pages/home.js";
import { renderCheckout } from "./pages/checkout.js";

const db = new pg.Pool({ connectionString: process.env.DATABASE_URL });

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  if (req.method === "GET" && url.pathname === "/") {
    const { rows } = await db.query("select id, name, price_cents from products where active order by name");
    res.writeHead(200, { "content-type": "text/html" });
    return res.end(renderHome(rows));
  }
  if (req.method === "GET" && url.pathname === "/checkout") {
    res.writeHead(200, { "content-type": "text/html" });
    return res.end(renderCheckout());
  }
  if (req.method === "POST" && url.pathname === "/orders") {
    let body = "";
    for await (const chunk of req) body += chunk;
    const order = JSON.parse(body);
    const { rows } = await db.query(
      "insert into orders (email, product_id, quantity) values ($1, $2, $3) returning id",
      [order.email, order.productId, order.quantity],
    );
    res.writeHead(201, { "content-type": "application/json" });
    return res.end(JSON.stringify({ id: rows[0].id }));
  }
  res.writeHead(404);
  res.end("Not found");
});

server.listen(process.env.PORT || 3000);
