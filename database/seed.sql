CREATE DATABASE IF NOT EXISTS jeevan_raksha_pharmacy;
USE jeevan_raksha_pharmacy;

INSERT INTO suppliers (supplier_id, supplier_name, contact_person, phone, created_at, updated_at) VALUES
(1, 'Apollo Distributors', 'Rajesh Gupta', '022-123456', NOW(), NOW()),
(2, 'MedPlus Supply Chain', 'Suresh Nair', '040-987654', NOW(), NOW()),
(3, 'Himalaya Wellness', 'Anjali Mehta', '080-223344', NOW(), NOW())
ON DUPLICATE KEY UPDATE supplier_name = VALUES(supplier_name), contact_person = VALUES(contact_person), phone = VALUES(phone);

INSERT INTO customers (customer_id, name, phone, city, created_at, updated_at) VALUES
(1, 'Rahul Sharma', '9876543210', 'Mumbai', NOW(), NOW()),
(2, 'Priya Verma', '9988776655', 'Delhi', NOW(), NOW()),
(3, 'Amit Patel', '8899776655', 'Ahmedabad', NOW(), NOW()),
(4, 'Sneha Reddy', '9123456780', 'Hyderabad', NOW(), NOW()),
(5, 'Vikram Singh', '7766554433', 'Mumbai', NOW(), NOW())
ON DUPLICATE KEY UPDATE name = VALUES(name), phone = VALUES(phone), city = VALUES(city);

INSERT INTO medicines (medicine_id, name, category, price, stock_quantity, expiry_date, supplier_id, created_at, updated_at) VALUES
(1, 'Dolo 650', 'Tablet', 30.00, 500, '2027-12-31', 1, NOW(), NOW()),
(2, 'Azithral 500', 'Tablet', 120.00, 50, '2026-05-20', 1, NOW(), NOW()),
(3, 'Benadryl', 'Syrup', 110.00, 20, '2026-11-15', 2, NOW(), NOW()),
(4, 'Combiflam', 'Tablet', 45.00, 200, '2028-01-01', 3, NOW(), NOW()),
(5, 'Insulin Pen', 'Injection', 800.00, 5, '2026-03-10', 2, NOW(), NOW())
ON DUPLICATE KEY UPDATE name = VALUES(name), category = VALUES(category), price = VALUES(price), stock_quantity = VALUES(stock_quantity), expiry_date = VALUES(expiry_date), supplier_id = VALUES(supplier_id);
