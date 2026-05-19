-- Скрипт обновления базы данных Avito Analytics
-- Добавляет поддержку отслеживания доходов и новых метрик (Phase 1+2)
-- Добавляет прогнозы просмотров и дашборды (Phase 3)
-- MySQL 8.0+

USE avito_analytics_new;

-- 1. Добавить новые столбцы в таблицу listing_analytics_cache
ALTER TABLE listing_analytics_cache
ADD COLUMN IF NOT EXISTS total_revenue DECIMAL(10, 2) DEFAULT 0,
ADD COLUMN IF NOT EXISTS margin DECIMAL(10, 2) DEFAULT 0,
ADD COLUMN IF NOT EXISTS payback_days DECIMAL(10, 2) DEFAULT 0;

-- 2. Создать таблицу для отслеживания доходов (если её еще нет)
CREATE TABLE IF NOT EXISTS listing_revenues (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    date DATE NOT NULL,
    revenue_amount DECIMAL(10, 2) NOT NULL,
    deals_count INT DEFAULT 1,
    source VARCHAR(50) DEFAULT 'manual',
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_date (listing_id, date)
);

-- 3. Обновить индексы для оптимизации запросов
ALTER TABLE listing_analytics_cache
ADD INDEX IF NOT EXISTS idx_roi (roi),
ADD INDEX IF NOT EXISTS idx_cpc (cpc),
ADD INDEX IF NOT EXISTS idx_margin (margin);

ALTER TABLE listing_revenues
ADD INDEX IF NOT EXISTS idx_listing_date (listing_id, date);

-- 4. Инициализировать новые столбцы для существующих записей (если нужно)
UPDATE listing_analytics_cache
SET total_revenue = 0, margin = 0, payback_days = 0
WHERE total_revenue IS NULL OR total_revenue = 0;

-- 5. Создать таблицу для прогнозов просмотров (Phase 3)
CREATE TABLE IF NOT EXISTS listing_forecasts (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    promotion_type VARCHAR(100),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    views_min INT DEFAULT 0,
    views_max INT DEFAULT 0,
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id (listing_id),
    INDEX idx_dates (start_date, end_date)
);

-- 6. Добавить колонки для исторических данных в listings (Phase 4)
ALTER TABLE listings
ADD COLUMN IF NOT EXISTS history_summarized BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS history_end_date DATE,
ADD INDEX IF NOT EXISTS idx_history_summarized (history_summarized);

-- 7. Создать таблицу исторического резюме (Phase 4)
CREATE TABLE IF NOT EXISTS listing_history_summaries (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,

    placement_cost DECIMAL(10, 2) DEFAULT 0,
    promotion_cost DECIMAL(10, 2) DEFAULT 0,
    appearance_cost DECIMAL(10, 2) DEFAULT 0,

    total_revenue DECIMAL(10, 2) DEFAULT 0,
    total_contacts INT DEFAULT 0,
    total_views INT DEFAULT 0,

    summary_end_date DATE NOT NULL,
    note TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    UNIQUE KEY unique_listing_summary (listing_id),
    INDEX idx_listing_id (listing_id),
    INDEX idx_summary_end_date (summary_end_date)
);

-- Успешное завершение обновления
SELECT 'Database update completed successfully!' AS status;
SELECT COUNT(*) as 'Users' FROM users;
SELECT COUNT(*) as 'Listings' FROM listings;
SELECT COUNT(*) as 'Revenues' FROM listing_revenues;
SELECT COUNT(*) as 'Forecasts' FROM listing_forecasts;
SELECT COUNT(*) as 'History Summaries' FROM listing_history_summaries;
