export function renderHome(products) {
  const items = products
    .map((p) => `<li><a href="/checkout?product=${p.id}">${p.name}</a> $${(p.price_cents / 100).toFixed(2)}</li>`)
    .join("\n");
  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Acme Bakery</title></head>
<body>
  <h1>Fresh bread, baked daily</h1>
  <ul>${items}</ul>
  <footer>Acme Bakery, 1 Example Street. hello@example.com</footer>
</body>
</html>`;
}
