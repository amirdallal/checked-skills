export function renderCheckout() {
  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Checkout - Acme Bakery</title></head>
<body>
  <h1>Checkout</h1>
  <form id="order">
    <input name="email" type="email" placeholder="Email">
    <input name="quantity" type="number" value="1" min="1">
    <button>Place order</button>
  </form>
  <script>
    document.getElementById("order").addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = new FormData(e.target);
      const productId = new URLSearchParams(location.search).get("product");
      await fetch("/orders", { method: "POST", body: JSON.stringify({
        email: form.get("email"), productId, quantity: Number(form.get("quantity")) }) });
      location.href = "/";
    });
  </script>
</body>
</html>`;
}
