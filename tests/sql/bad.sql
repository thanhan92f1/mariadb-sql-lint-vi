-- Each statement breaks at least one rule; tests check the exact findings.
SET NAMES utf8;

CREATE TABLE audit_log (
  message VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_general_ci;

CREATE TABLE `order` (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  total_price DOUBLE NOT NULL,
  `key` VARCHAR(40) NULL,
  CONSTRAINT fk_order_customer FOREIGN KEY (customer_id) REFERENCES customers (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE customers ADD COLUMN phone VARCHAR(20) NOT NULL;

ALTER TABLE customers
  MODIFY COLUMN status ENUM('new', 'active', 'blocked') NOT NULL DEFAULT 'new',
  ALGORITHM=INPLACE, LOCK=NONE;

ALTER TABLE customers DROP COLUMN legacy_code, ALGORITHM=INPLACE, LOCK=NONE;

DROP TABLE IF EXISTS tmp_import;

CREATE OR REPLACE VIEW v_orders AS SELECT o.*, c.email FROM `order` o JOIN customers c ON c.id = o.customer_id;
