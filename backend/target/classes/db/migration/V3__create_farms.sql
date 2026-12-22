CREATE TABLE farms (
                       id BIGINT AUTO_INCREMENT PRIMARY KEY,
                       owner_id BIGINT NOT NULL,
                       name VARCHAR(100) NOT NULL,
                       location VARCHAR(200) NOT NULL,
                       total_area_m2 DECIMAL(12,2) NOT NULL,
                       water_source VARCHAR(50) NOT NULL,
                       available_water_litres DECIMAL(14,2) NOT NULL,
                       created_at TIMESTAMP(6) NOT NULL,
                       updated_at TIMESTAMP(6) NOT NULL,
                       FOREIGN KEY (owner_id) REFERENCES users(id)
);