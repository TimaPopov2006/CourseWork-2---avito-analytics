-- Аналитическая система Авито
-- MySQL 8.0+

CREATE DATABASE IF NOT EXISTS avito_analytics_new
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE avito_analytics_new;

-- 1. Пользователи системы
CREATE TABLE IF NOT EXISTS users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    INDEX idx_email (email),
    INDEX idx_username (username)
);

-- 2. Аккаунты Авито (OAuth2 токены)
CREATE TABLE IF NOT EXISTS avito_accounts (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    avito_user_id VARCHAR(100) UNIQUE,
    access_token VARCHAR(500),
    refresh_token VARCHAR(500),
    token_expires_at DATETIME,
    is_connected BOOLEAN DEFAULT FALSE,
    last_sync DATETIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_avito_user_id (avito_user_id)
);

-- 3. Объявления
CREATE TABLE IF NOT EXISTS listings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    avito_listing_id VARCHAR(100),
    title VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100),
    price DECIMAL(10, 2),
    status ENUM('active', 'completed', 'archived') DEFAULT 'active',
    region VARCHAR(100),
    history_summarized BOOLEAN DEFAULT FALSE,
    history_end_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_avito_listing_id (avito_listing_id),
    INDEX idx_history_summarized (history_summarized)
);

-- 4. Услуга "Размещение"
CREATE TABLE IF NOT EXISTS placement_services (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    duration_days INT NOT NULL,
    contact_limit INT,
    price DECIMAL(10, 2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id (listing_id),
    INDEX idx_dates (start_date, end_date)
);

-- 5. Услуга "Продвижение"
CREATE TABLE IF NOT EXISTS promotion_services (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    promotion_type VARCHAR(50) NOT NULL,
    budget DECIMAL(10, 2) NOT NULL,
    expected_views INT,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_listing_id (listing_id),
    INDEX idx_type (promotion_type),
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE
);

-- 6. Услуги "Визуальные улучшения"
CREATE TABLE IF NOT EXISTS appearance_services (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    service_name VARCHAR(100) NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id (listing_id)
);

-- 7. Ежедневная статистика
CREATE TABLE IF NOT EXISTS daily_stats (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    date DATE NOT NULL,
    organic_views INT DEFAULT 0,
    promoted_views INT DEFAULT 0,
    total_views INT DEFAULT 0,
    contacts_phone INT DEFAULT 0,
    contacts_chat INT DEFAULT 0,
    total_contacts INT DEFAULT 0,
    favorites INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id_date (listing_id, date),
    UNIQUE KEY unique_listing_date (listing_id, date)
);

-- 8. Рекомендации системы
CREATE TABLE IF NOT EXISTS recommendations (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL,
    recommendation_text TEXT NOT NULL,
    recommendation_type ENUM('info', 'warning', 'success') DEFAULT 'info',
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id (listing_id),
    INDEX idx_created_at (created_at)
);

-- 9. Справочник типов услуг
CREATE TABLE IF NOT EXISTS service_type_catalog (
    id INT PRIMARY KEY AUTO_INCREMENT,
    service_category VARCHAR(50) NOT NULL,
    service_name VARCHAR(100) NOT NULL,
    description TEXT,
    base_price DECIMAL(10, 2),
    currency VARCHAR(10) DEFAULT 'RUB',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_category (service_category)
);

-- 10. Логи импорта из Авито API
CREATE TABLE IF NOT EXISTS import_logs (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    import_type VARCHAR(50),
    listings_count INT DEFAULT 0,
    status ENUM('pending', 'success', 'failed') DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id_created_at (user_id, created_at)
);

-- 11. Кэш агрегированной аналитики
CREATE TABLE IF NOT EXISTS listing_analytics_cache (
    id INT PRIMARY KEY AUTO_INCREMENT,
    listing_id INT NOT NULL UNIQUE,
    total_views INT DEFAULT 0,
    total_organic_views INT DEFAULT 0,
    total_promoted_views INT DEFAULT 0,
    total_contacts INT DEFAULT 0,
    total_favorites INT DEFAULT 0,
    total_spent DECIMAL(10, 2) DEFAULT 0,
    total_revenue DECIMAL(10, 2) DEFAULT 0,
    roi DECIMAL(10, 2) DEFAULT 0,
    cpc DECIMAL(10, 2) DEFAULT 0,
    avg_contact_value DECIMAL(10, 2) DEFAULT 0,
    margin DECIMAL(10, 2) DEFAULT 0,
    payback_days DECIMAL(10, 2) DEFAULT 0,
    contact_limit_reached BOOLEAN DEFAULT FALSE,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (listing_id) REFERENCES listings(id) ON DELETE CASCADE,
    INDEX idx_listing_id (listing_id),
    INDEX idx_roi (roi),
    INDEX idx_cpc (cpc)
);

-- Таблица доходов от объявлений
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

-- Прогнозы просмотров от Авито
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

-- 19. Историческое резюме для старых объявлений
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

-- Заполнение справочника типов услуг
INSERT INTO service_type_catalog (service_category, service_name, description, base_price) VALUES
('placement', 'Размещение 7 дней', 'Размещение объявления на 7 дней без лимита контактов', 1801),
('placement', 'Размещение 14 дней', 'Размещение объявления на 14 дней с лимитом 10 контактов', 410),
('placement', 'Размещение 30 дней', 'Размещение объявления на 30 дней с лимитом 14 контактов', 630),
('promotion', 'Продвижение х10', 'Продвижение с множителем 10x', 525),
('promotion', 'Продвижение х20', 'Продвижение с множителем 20x', 1050),
('promotion', 'Бюджетное продвижение', 'Экономный вариант продвижения', 250),
('appearance', 'Выделить цену цветом', 'Выделить цену на 7 дней', 378),
('appearance', 'XL-объявление', 'Большая карточка в результатах поиска', 320),
('appearance', 'Значки (за штуку)', 'Значки на XL-объявлении', 106),
('appearance', 'Значки Top', 'Значок Top (рейтинг)', 106),
('appearance', 'Значки Brand', 'Значок Brand (бренд)', 106),
('appearance', 'Значки Fast', 'Значок Fast (быстрый ответ)', 106);

-- Тестовые пользователи (опционально)
INSERT INTO users (username, email, password_hash, full_name) VALUES
('testuser', 'test@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5YmMxSUFUqI0a', 'Test User');

CREATE INDEX idx_listings_user_status ON listings(user_id, status);
CREATE INDEX idx_daily_stats_listing_date ON daily_stats(listing_id, date);
CREATE INDEX idx_placement_services_listing ON placement_services(listing_id);
CREATE INDEX idx_promotion_services_listing ON promotion_services(listing_id);
CREATE INDEX idx_appearance_services_listing ON appearance_services(listing_id);
