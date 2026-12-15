# acme-shop

The web shop for Acme Bakery: a product list, a cart and a checkout page, served by a small Node app with a
Postgres database.

## Run it

```sh
npm install
npm run dev        # http://localhost:3000
npm test
```

Set `DATABASE_URL` to a local Postgres before `npm run dev`. Migrations live in `migrations/` and run in file order.

## Layout

- `src/server.js` - the HTTP server and routes
- `src/pages/` - the pages, rendered on the server
- `migrations/` - SQL migrations
- `notes/` - meeting notes with the client

Production is https://shop.example.com. Deploys go out from `main` after CI passes.
