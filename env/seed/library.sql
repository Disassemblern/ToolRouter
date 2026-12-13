-- A small library for the sqlite server: books, members and loans.
-- The members are made up. `toolrouter env sandbox` builds env/sandbox/library.db from this file.

CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER NOT NULL,
    genre TEXT NOT NULL,
    copies INTEGER NOT NULL
);

CREATE TABLE members (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    joined TEXT NOT NULL
);

-- returned is NULL while the book is still out.
CREATE TABLE loans (
    id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    loaned TEXT NOT NULL,
    due TEXT NOT NULL,
    returned TEXT
);

INSERT INTO books (id, title, author, year, genre, copies) VALUES
    (1, 'Pride and Prejudice', 'Jane Austen', 1813, 'novel', 2),
    (2, 'Moby-Dick', 'Herman Melville', 1851, 'adventure', 1),
    (3, 'Frankenstein', 'Mary Shelley', 1818, 'horror', 2),
    (4, 'Dracula', 'Bram Stoker', 1897, 'horror', 1),
    (5, 'The Time Machine', 'H. G. Wells', 1895, 'science fiction', 2),
    (6, 'Crime and Punishment', 'Fyodor Dostoevsky', 1866, 'novel', 1),
    (7, 'Anna Karenina', 'Leo Tolstoy', 1878, 'novel', 1),
    (8, 'War and Peace', 'Leo Tolstoy', 1869, 'novel', 1),
    (9, 'Great Expectations', 'Charles Dickens', 1861, 'novel', 2),
    (10, 'Jane Eyre', 'Charlotte Brontë', 1847, 'novel', 1),
    (11, 'Wuthering Heights', 'Emily Brontë', 1847, 'novel', 1),
    (12, 'The Adventures of Sherlock Holmes', 'Arthur Conan Doyle', 1892, 'mystery', 3),
    (13, 'Alice''s Adventures in Wonderland', 'Lewis Carroll', 1865, 'children', 2),
    (14, 'The Count of Monte Cristo', 'Alexandre Dumas', 1844, 'adventure', 1),
    (15, 'Les Misérables', 'Victor Hugo', 1862, 'novel', 1),
    (16, 'The Picture of Dorian Gray', 'Oscar Wilde', 1890, 'novel', 1),
    (17, 'Treasure Island', 'Robert Louis Stevenson', 1883, 'adventure', 2),
    (18, 'Little Women', 'Louisa May Alcott', 1868, 'novel', 1),
    (19, 'Çalıkuşu', 'Reşat Nuri Güntekin', 1922, 'novel', 2),
    (20, 'Kürk Mantolu Madonna', 'Sabahattin Ali', 1943, 'novel', 3);

INSERT INTO members (id, name, email, joined) VALUES
    (1, 'Ayse Demir', 'ayse@example.com', '2024-02-11'),
    (2, 'Burak Sahin', 'burak@example.com', '2024-05-03'),
    (3, 'Clara Novak', 'clara@example.com', '2024-09-21'),
    (4, 'Daniel Okafor', 'daniel@example.com', '2025-01-15'),
    (5, 'Emre Celik', 'emre@example.com', '2025-03-08'),
    (6, 'Fatma Kurt', 'fatma@example.com', '2025-06-30'),
    (7, 'George Miller', 'george@example.com', '2025-10-02'),
    (8, 'Hana Sato', 'hana@example.com', '2025-12-19'),
    (9, 'Ivan Petrov', 'ivan@example.com', '2026-01-07'),
    (10, 'Julia Costa', 'julia@example.com', '2026-02-24');

INSERT INTO loans (id, book_id, member_id, loaned, due, returned) VALUES
    (1, 1, 1, '2026-01-05', '2026-01-26', '2026-01-20'),
    (2, 12, 2, '2026-01-08', '2026-01-29', '2026-01-28'),
    (3, 5, 3, '2026-01-12', '2026-02-02', '2026-02-05'),
    (4, 19, 4, '2026-01-15', '2026-02-05', '2026-02-01'),
    (5, 3, 5, '2026-01-20', '2026-02-10', '2026-02-09'),
    (6, 20, 1, '2026-01-27', '2026-02-17', '2026-02-12'),
    (7, 9, 6, '2026-02-02', '2026-02-23', '2026-02-20'),
    (8, 13, 7, '2026-02-06', '2026-02-27', '2026-03-03'),
    (9, 2, 8, '2026-02-10', '2026-03-03', NULL),
    (10, 15, 2, '2026-02-14', '2026-03-07', '2026-03-01'),
    (11, 7, 9, '2026-02-18', '2026-03-11', NULL),
    (12, 12, 3, '2026-02-21', '2026-03-14', '2026-03-10'),
    (13, 17, 10, '2026-02-25', '2026-03-18', NULL),
    (14, 4, 5, '2026-03-01', '2026-03-22', NULL),
    (15, 20, 6, '2026-03-03', '2026-03-24', NULL),
    (16, 10, 1, '2026-03-05', '2026-03-26', NULL),
    (17, 6, 4, '2026-03-07', '2026-03-28', '2026-03-12'),
    (18, 14, 7, '2026-03-09', '2026-03-30', NULL),
    (19, 12, 8, '2026-03-11', '2026-04-01', NULL),
    (20, 19, 2, '2026-03-12', '2026-04-02', NULL);
