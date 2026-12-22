CREATE TABLE weather_observations (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    temperature_c DECIMAL(5,2) NOT NULL,
    humidity_pct DECIMAL(5,2) NOT NULL,
    rainfall_mm DECIMAL(6,2) NOT NULL,
    et0_mm DECIMAL(5,2) NOT NULL,
    conditions VARCHAR(50) NOT NULL,
    source VARCHAR(20) NOT NULL,
    observed_at TIMESTAMP(6) NOT NULL,
    INDEX idx_weather_farm_time (farm_id, observed_at),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);

CREATE TABLE weather_forecasts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    forecast_date DATE NOT NULL,
    temp_min_c DECIMAL(5,2) NOT NULL,
    temp_max_c DECIMAL(5,2) NOT NULL,
    humidity_pct DECIMAL(5,2) NOT NULL,
    rainfall_mm DECIMAL(6,2) NOT NULL,
    rain_probability_pct DECIMAL(5,2) NOT NULL,
    conditions VARCHAR(50) NOT NULL,
    source VARCHAR(20) NOT NULL,
    fetched_at TIMESTAMP(6) NOT NULL,
    INDEX idx_forecast_farm_date (farm_id, forecast_date),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);
