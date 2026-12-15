create table products (
  id serial primary key,
  name text not null,
  price_cents integer not null,
  active boolean not null default true
);

create table orders (
  id serial primary key,
  email text not null,
  product_id integer not null references products (id),
  quantity integer not null default 1,
  created_at timestamptz not null default now()
);
