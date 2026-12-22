CREATE TABLE sensors (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sensor_id VARCHAR(50) NOT NULL UNIQUE,
    zone_id BIGINT NOT NULL,
    source VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    last_seen_at TIMESTAMP(6) NULL,
    created_at TIMESTAMP(6) NOT NULL,
    FOREIGN KEY (zone_id) REFERENCES zones(id) ON DELETE CASCADE
);

CREATE TABLE sensor_readings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sensor_id VARCHAR(50) NOT NULL,
    zone_id BIGINT NOT NULL,
    soil_moisture_pct DECIMAL(5,2),
    soil_temperature_c DECIMAL(5,2),
    air_temperature_c DECIMAL(5,2),
    humidity_pct DECIMAL(5,2),
    status VARCHAR(20) NOT NULL,
    recorded_at TIMESTAMP(6) NOT NULL,
    INDEX idx_readings_zone_time (zone_id, recorded_at),
    FOREIGN KEY (zone_id) REFERENCES zones(id) ON DELETE CASCADE
);
