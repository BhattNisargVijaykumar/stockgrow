-- StockGrow Database Schema for MySQL / phpMyAdmin
-- Import this file directly in phpMyAdmin (http://localhost/phpmyadmin)

CREATE DATABASE IF NOT EXISTS `stockgrow`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `stockgrow`;

-- 1. Clients / Portfolio Profiles (supports sharing with clients)
CREATE TABLE IF NOT EXISTS `clients` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(160) DEFAULT NULL,
  `phone` VARCHAR(30) DEFAULT NULL,
  `share_token` VARCHAR(64) NOT NULL UNIQUE,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Bookmarked Stocks & Assets (pinned items appear first)
CREATE TABLE IF NOT EXISTS `bookmarks` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `client_id` INT UNSIGNED NOT NULL DEFAULT 1,
  `symbol` VARCHAR(40) NOT NULL,
  `name` VARCHAR(160) NOT NULL,
  `asset_type` ENUM('STOCK', 'GOLD', 'SILVER') NOT NULL DEFAULT 'STOCK',
  `exchange` VARCHAR(40) NOT NULL DEFAULT 'NSE',
  `display_order` INT NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uniq_client_symbol` (`client_id`, `symbol`),
  CONSTRAINT `fk_bookmarks_client` FOREIGN KEY (`client_id`) REFERENCES `clients`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Personal & Client Portfolio Holdings
CREATE TABLE IF NOT EXISTS `portfolio_holdings` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `client_id` INT UNSIGNED NOT NULL DEFAULT 1,
  `symbol` VARCHAR(40) NOT NULL,
  `asset_name` VARCHAR(160) NOT NULL,
  `asset_type` ENUM('STOCK', 'GOLD_24K', 'GOLD_22K', 'SILVER') NOT NULL DEFAULT 'STOCK',
  `vendor_or_exchange` VARCHAR(80) NOT NULL DEFAULT 'NSE',
  `quantity` DECIMAL(14, 4) NOT NULL,
  `buy_price` DECIMAL(14, 2) NOT NULL,
  `buy_date` DATE NOT NULL,
  `notes` VARCHAR(255) DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT `fk_holdings_client` FOREIGN KEY (`client_id`) REFERENCES `clients`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. MCX & Ahmedabad Local Vendor Bullion Rates
CREATE TABLE IF NOT EXISTS `bullion_rates` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `source_name` VARCHAR(100) NOT NULL UNIQUE,
  `category` ENUM('MCX', 'BRANDED', 'AHMEDABAD_LOCAL') NOT NULL DEFAULT 'AHMEDABAD_LOCAL',
  `city` VARCHAR(60) NOT NULL DEFAULT 'Ahmedabad',
  `gold_24k_10g` DECIMAL(12, 2) NOT NULL,
  `gold_22k_10g` DECIMAL(12, 2) NOT NULL,
  `gold_18k_10g` DECIMAL(12, 2) NOT NULL,
  `silver_1kg` DECIMAL(12, 2) NOT NULL,
  `making_charge_note` VARCHAR(100) DEFAULT NULL,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Seed Default Client (No default bookmarks or portfolio holdings)
INSERT IGNORE INTO `clients` (`id`, `name`, `email`, `phone`, `share_token`) VALUES
(1, 'My Personal Portfolio', 'owner@stockgrow.local', '+91-9876543210', 'personal-portfolio-2026');

-- Seed MCX & Ahmedabad Bullion Rates
INSERT IGNORE INTO `bullion_rates` (`source_name`, `category`, `city`, `gold_24k_10g`, `gold_22k_10g`, `gold_18k_10g`, `silver_1kg`, `making_charge_note`) VALUES
('MCX India (Futures)', 'MCX', 'Mumbai / National', 78450.00, 71910.00, 58840.00, 93200.00, 'Spot / Futures Benchmark (Excl. GST)'),
('Manek Chowk Bullion', 'AHMEDABAD_LOCAL', 'Ahmedabad', 78600.00, 72050.00, 58950.00, 93500.00, 'Local Bullion Cash/RTGS Rate'),
('Zaveri Bazaar Ahmedabad', 'AHMEDABAD_LOCAL', 'Ahmedabad', 78650.00, 72100.00, 58990.00, 93600.00, 'Local Wholesale Rate'),
('Tanishq (C.G. Road)', 'BRANDED', 'Ahmedabad', 79850.00, 73200.00, 59900.00, 95400.00, 'Making charges 8% - 14% extra'),
('Kalyan Jewellers (SG Highway)', 'BRANDED', 'Ahmedabad', 79600.00, 72980.00, 59720.00, 95100.00, 'Making charges 7% - 12% extra'),
('Malabar Gold (Satellite)', 'BRANDED', 'Ahmedabad', 79500.00, 72890.00, 59650.00, 94900.00, 'One India One Gold Rate'),
('Joyalukkas (Prahlad Nagar)', 'BRANDED', 'Ahmedabad', 79550.00, 72920.00, 59680.00, 95000.00, 'Making charges 6.5% - 12% extra');
