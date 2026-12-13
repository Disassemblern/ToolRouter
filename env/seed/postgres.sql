-- The online shop of Notebook Corner, for the postgres server.
-- All names and numbers are made up. Prices are in Turkish lira.
-- Plain SQL that runs on PostgreSQL and SQLite, so the unit tests can check it.

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL,
    joined_on DATE NOT NULL
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    price NUMERIC(8, 2) NOT NULL CHECK (price > 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    ordered_on DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'shipped', 'delivered', 'cancelled'))
);

INSERT INTO customers (id, name, email, city, joined_on) VALUES
    (1, 'Ayse Demir', 'ayse.demir@example.com', 'Izmir', '2025-11-03'),
    (2, 'John Miller', 'john.miller@example.com', 'Manchester', '2025-11-20'),
    (3, 'Zeynep Arslan', 'zeynep.arslan@example.com', 'Istanbul', '2025-12-01'),
    (4, 'Can Ozturk', 'can.ozturk@example.com', 'Ankara', '2025-12-14'),
    (5, 'Maria Rossi', 'maria.rossi@example.com', 'Milan', '2026-01-05'),
    (6, 'Emre Sahin', 'emre.sahin@example.com', 'Bursa', '2026-01-18'),
    (7, 'Hannah Weber', 'hannah.weber@example.com', 'Munich', '2026-02-02'),
    (8, 'Selin Koc', 'selin.koc@example.com', 'Izmir', '2026-02-11'),
    (9, 'Yusuf Celik', 'yusuf.celik@example.com', 'Antalya', '2026-02-27'),
    (10, 'Laura Martin', 'laura.martin@example.com', 'Lyon', '2026-03-08');

INSERT INTO products (id, name, category, price, stock) VALUES
    (1, 'Notebook A5', 'notebooks', 90.00, 140),
    (2, 'Notebook A4', 'notebooks', 120.00, 85),
    (3, 'Fountain pen', 'pens', 300.00, 40),
    (4, 'Gel pen set', 'pens', 150.00, 60),
    (5, 'Desk lamp', 'desk', 700.00, 12),
    (6, 'Desk organizer', 'desk', 350.00, 25),
    (7, 'Sticky notes', 'paper', 45.00, 200),
    (8, 'Planner 2027', 'paper', 250.00, 70),
    (9, 'Sketchbook A4', 'art', 160.00, 35),
    (10, 'Watercolor set', 'art', 420.00, 18),
    (11, 'Pencil case', 'bags', 180.00, 0),
    (12, 'Ruler 30 cm', 'desk', 35.00, 150);

INSERT INTO orders (id, customer_id, product_id, quantity, ordered_on, status) VALUES
    (1, 1, 1, 3, '2026-01-04', 'delivered'),
    (2, 3, 3, 1, '2026-01-06', 'delivered'),
    (3, 2, 5, 1, '2026-01-09', 'delivered'),
    (4, 4, 7, 5, '2026-01-12', 'delivered'),
    (5, 1, 4, 2, '2026-01-15', 'delivered'),
    (6, 5, 10, 1, '2026-01-19', 'delivered'),
    (7, 6, 1, 10, '2026-01-23', 'delivered'),
    (8, 3, 8, 2, '2026-01-28', 'cancelled'),
    (9, 7, 9, 2, '2026-02-02', 'delivered'),
    (10, 2, 3, 1, '2026-02-05', 'delivered'),
    (11, 8, 6, 1, '2026-02-09', 'delivered'),
    (12, 4, 2, 4, '2026-02-12', 'delivered'),
    (13, 9, 11, 2, '2026-02-16', 'delivered'),
    (14, 5, 12, 3, '2026-02-19', 'delivered'),
    (15, 6, 5, 1, '2026-02-23', 'cancelled'),
    (16, 1, 8, 1, '2026-02-26', 'delivered'),
    (17, 10, 1, 6, '2026-03-02', 'delivered'),
    (18, 7, 4, 1, '2026-03-04', 'delivered'),
    (19, 3, 10, 1, '2026-03-06', 'shipped'),
    (20, 8, 3, 2, '2026-03-09', 'shipped'),
    (21, 2, 7, 10, '2026-03-10', 'shipped'),
    (22, 9, 2, 2, '2026-03-11', 'shipped'),
    (23, 4, 5, 1, '2026-03-12', 'pending'),
    (24, 10, 6, 1, '2026-03-12', 'pending'),
    (25, 6, 9, 3, '2026-03-13', 'pending'),
    (26, 1, 12, 2, '2026-03-13', 'pending'),
    (27, 5, 11, 1, '2026-03-13', 'cancelled'),
    (28, 8, 1, 4, '2026-03-13', 'pending');
