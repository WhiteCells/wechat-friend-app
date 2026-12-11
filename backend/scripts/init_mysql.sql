-- Native MySQL 8.0/8.4 development initialization.
-- Change the password below before using this beyond a local development machine.
-- Run as a MySQL administrator:
--   mysql -u root -p < scripts/init_mysql.sql

CREATE DATABASE IF NOT EXISTS activation_service
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

CREATE DATABASE IF NOT EXISTS activation_service_test
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'activation_app'@'localhost'
    IDENTIFIED BY 'activation_app_password';
CREATE USER IF NOT EXISTS 'activation_app'@'127.0.0.1'
    IDENTIFIED BY 'activation_app_password';

ALTER USER 'activation_app'@'localhost'
    IDENTIFIED BY 'activation_app_password';
ALTER USER 'activation_app'@'127.0.0.1'
    IDENTIFIED BY 'activation_app_password';

GRANT ALL PRIVILEGES ON activation_service.* TO 'activation_app'@'localhost';
GRANT ALL PRIVILEGES ON activation_service.* TO 'activation_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON activation_service_test.* TO 'activation_app'@'localhost';
GRANT ALL PRIVILEGES ON activation_service_test.* TO 'activation_app'@'127.0.0.1';

FLUSH PRIVILEGES;
