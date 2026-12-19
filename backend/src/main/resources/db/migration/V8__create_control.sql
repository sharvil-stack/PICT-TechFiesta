CREATE TABLE pumps (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    pump_id VARCHAR(50) NOT NULL,
    flow_rate_lpm DECIMAL(8,2) NOT NULL,
    max_volume_litres DECIMAL(12,2) NOT NULL,
    max_duration_minutes INT NOT NULL,
    state VARCHAR(10) NOT NULL,
    controller_status VARCHAR(20) NOT NULL,
    on_since TIMESTAMP(6) NULL,
    UNIQUE KEY uq_pump (farm_id, pump_id),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);

CREATE TABLE valves (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    farm_id BIGINT NOT NULL,
    valve_id VARCHAR(50) NOT NULL,
    state VARCHAR(10) NOT NULL,
    controller_status VARCHAR(20) NOT NULL,
    UNIQUE KEY uq_valve (farm_id, valve_id),
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);

CREATE TABLE farm_control_state (
    farm_id BIGINT PRIMARY KEY,
    mode VARCHAR(20) NOT NULL,
    emergency_stopped BOOLEAN NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL,
    FOREIGN KEY (farm_id) REFERENCES farms(id) ON DELETE CASCADE
);
