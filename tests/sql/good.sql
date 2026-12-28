-- A clean migration: no findings expected.
CREATE TABLE customers (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(190) NOT NULL,
  full_name VARCHAR(100) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'new',
  UNIQUE KEY uk_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE orders (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  customer_id INT UNSIGNED NOT NULL,
  total DECIMAL(15, 2) NOT NULL DEFAULT 0,
  note VARCHAR(200) NULL COMMENT 'Ghi chú; có dấu chấm phẩy',
  PRIMARY KEY (id),
  KEY idx_customer (customer_id),
  CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE orders
  ADD COLUMN paid_at DATETIME NULL AFTER total,
  ADD COLUMN currency CHAR(3) NOT NULL DEFAULT 'VND',
  ALGORITHM=INSTANT, LOCK=NONE;

CREATE INDEX idx_paid_at ON orders (paid_at) ALGORITHM=INPLACE LOCK=NONE;

CREATE VIEW v_order_totals AS SELECT o.id, o.total, c.email FROM orders o JOIN customers c ON c.id = o.customer_id;

DELIMITER //
CREATE PROCEDURE order_count(IN p_customer INT UNSIGNED)
BEGIN
  SELECT COUNT(*) FROM orders WHERE customer_id = p_customer;
END//
DELIMITER ;
