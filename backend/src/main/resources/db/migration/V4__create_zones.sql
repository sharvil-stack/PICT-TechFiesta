CREATE TABLE zones (
                       id BIGINT AUTO_INCREMENT PRIMARY KEY,
                       farm_id BIGINT NOT NULL,
                       name VARCHAR(100) NOT NULL,
                       area_m2 DECIMAL(12,2) NOT NULL,
                       crop VARCHAR(50) NOT NULL,
                       soil_type VARCHAR(50) NOT NULL,
                       growth_stage VARCHAR(30) NOT NULL,
                       root_depth_m DECIMAL(4,2) NOT NULL,
                       irrigation_efficiency DECIMAL(3,2) NOT NULL,
                       pump_id VARCHAR(50),
                       valve_id VARCHAR(50),
                       status VARCHAR(20) NOT NULL,
                       FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);