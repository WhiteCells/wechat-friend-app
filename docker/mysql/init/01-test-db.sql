-- Runs once on a fresh Docker volume, after the MYSQL_* user/database init.
CREATE DATABASE IF NOT EXISTS activation_service_test
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

GRANT ALL PRIVILEGES ON activation_service_test.* TO 'activation_app'@'%';
FLUSH PRIVILEGES;
