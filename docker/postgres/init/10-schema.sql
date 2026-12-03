CREATE TABLE IF NOT EXISTS public.customers
(
    customer_id  integer PRIMARY KEY,
    full_name    text NOT NULL,
    email        text NOT NULL,
    city         text NOT NULL,
    province     text NOT NULL,
    signup_date  date NOT NULL,
    gender       text NOT NULL
);

CREATE TABLE IF NOT EXISTS public.products
(
    product_id   integer PRIMARY KEY,
    product_name text NOT NULL,
    category     text NOT NULL,
    brand        text NOT NULL,
    unit_price   numeric(12, 2) NOT NULL CHECK (unit_price > 0),
    cost_price   numeric(12, 2) NOT NULL CHECK (cost_price >= 0)
);

CREATE TABLE IF NOT EXISTS public.orders
(
    order_id        integer PRIMARY KEY,
    customer_id     integer NOT NULL REFERENCES public.customers(customer_id),
    order_timestamp timestamp NOT NULL,
    status          text NOT NULL,
    payment_method  text NOT NULL
);

CREATE TABLE IF NOT EXISTS public.order_items
(
    order_item_id integer PRIMARY KEY,
    order_id      integer NOT NULL REFERENCES public.orders(order_id),
    product_id    integer NOT NULL REFERENCES public.products(product_id),
    quantity      smallint NOT NULL CHECK (quantity > 0),
    unit_price    numeric(12, 2) NOT NULL CHECK (unit_price > 0),
    discount_pct  numeric(5, 2) NOT NULL CHECK (discount_pct BETWEEN 0 AND 90)
);

CREATE PUBLICATION ecommerce_publication
    FOR TABLE public.customers, public.products, public.orders, public.order_items;
