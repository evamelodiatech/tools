-- File: sql/install.mysql.utf8.sql
-- Version: 1.0.0
CREATE TABLE IF NOT EXISTS `#__inatural_health_sources` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `source_name` VARCHAR(100) NOT NULL COMMENT 'Nome testata mostrato sul sito',
  `feed_url` VARCHAR(512) NOT NULL COMMENT 'Endpoint XML RSS 2.0 / Atom',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=attivo, 0=disabilitato',
  `last_fetched_at` DATETIME NULL DEFAULT NULL COMMENT 'Ultimo scaricamento riuscito',
  `last_error` VARCHAR(255) NULL DEFAULT NULL COMMENT 'Ultimo errore rilevato per diagnostica',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_feed_url` (`feed_url`(255)),
  INDEX `idx_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `#__inatural_health_news` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `article_hash` CHAR(64) NOT NULL COMMENT 'SHA-256 dell URL canonico per idempotenza ETL (INSERT IGNORE)',
  `source` VARCHAR(100) NOT NULL COMMENT 'Nome testata (es. ANSA Salute, Repubblica Salute)',
  `title` VARCHAR(255) NOT NULL COMMENT 'Titolo notizia dal feed RSS',
  `summary` VARCHAR(500) NULL DEFAULT NULL COMMENT 'Estratto breve (max ~220 char) per conformità copyright',
  `url` VARCHAR(512) NOT NULL COMMENT 'Link diretto alla fonte originale',
  `published_at` DATETIME NOT NULL COMMENT 'Data pubblicazione UTC normalizzata dal feed',
  `news_type` ENUM('generale', 'natural') NOT NULL DEFAULT 'generale' COMMENT 'Classificazione automatica ETL',
  `matched_keyword` VARCHAR(100) NULL DEFAULT NULL COMMENT 'Prima keyword whitelist che ha classificato natural',
  `priority` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '1=bassa (default), 2=media, 3=alta',
  `editorial_comment` TEXT NULL DEFAULT NULL COMMENT 'Commento analitico di Eva Melodia',
  `is_published` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=visibile su frontend, 0=nascosto',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_article_hash` (`article_hash`),
  INDEX `idx_frontend_query` (`is_published`, `news_type`, `priority`, `published_at`),
  INDEX `idx_keyword` (`matched_keyword`),
  FULLTEXT KEY `ft_search_content` (`title`, `summary`, `editorial_comment`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO `#__inatural_health_sources` (`source_name`, `feed_url`, `is_active`) VALUES
('ANSA Salute', 'https://ansa.it', 1),
('Il Sole 24 Ore Salute', 'https://ilsole24ore.com', 1),
('Repubblica Salute', 'https://repubblica.it', 1);
