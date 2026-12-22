CREATE TABLE irrigation_schedules (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    zone_id BIGINT NOT NULL,
    days_of_week VARCHAR(40) NOT NULL,
    start_time TIME NOT NULL,
    target_volume_litres DECIMAL(12,2) NOT NULL,
    enabled BOOLEAN NOT NULL,
    last_run_date DATE NULL,
    created_at TIMESTAMP(6) NOT NULL,
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE,
    FOREIGN KEY (zone_id) REFERENCES zones(id) ON DELETE CASCADE
);

CREATE TABLE notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    farm_id BIGINT NOT NULL,
    type VARCHAR(40) NOT NULL,
    severity VARCHAR(10) NOT NULL,
    status VARCHAR(15) NOT NULL,
    title VARCHAR(120) NOT NULL,
    message VARCHAR(500) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL,
    INDEX idx_notif_user_time (user_id, created_at),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);

CREATE TABLE weekly_reports (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    week_start DATE NOT NULL,
    week_end DATE NOT NULL,
    total_water_litres DECIMAL(14,2) NOT NULL,
    irrigation_events INT NOT NULL,
    emergency_stops INT NOT NULL,
    alerts_raised INT NOT NULL,
    recommendations_made INT NOT NULL,
    total_rainfall_mm DECIMAL(8,2) NOT NULL,
    avg_temperature_c DECIMAL(5,2),
    avg_humidity_pct DECIMAL(5,2),
    status VARCHAR(20) NOT NULL,
    narrative VARCHAR(4000),
    narrative_language VARCHAR(10),
    created_at TIMESTAMP(6) NOT NULL,
    narrative_at TIMESTAMP(6) NULL,
    UNIQUE KEY uq_report_week (farm_id, week_start),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);

CREATE TABLE weekly_report_zones (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    report_id BIGINT NOT NULL,
    zone_id BIGINT NOT NULL,
    zone_name VARCHAR(100) NOT NULL,
    crop VARCHAR(50) NOT NULL,
    water_litres DECIMAL(14,2) NOT NULL,
    irrigation_events INT NOT NULL,
    avg_soil_moisture_pct DECIMAL(5,2),
    min_soil_moisture_pct DECIMAL(5,2),
    max_soil_moisture_pct DECIMAL(5,2),
    FOREIGN KEY (report_id) REFERENCES weekly_reports(id) ON DELETE CASCADE
);
