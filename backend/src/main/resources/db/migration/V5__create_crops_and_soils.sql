CREATE TABLE crops (
                       id BIGINT AUTO_INCREMENT PRIMARY KEY,
                       name VARCHAR(50) NOT NULL UNIQUE,
                       crop_type VARCHAR(30) NOT NULL,
                       kc_initial DECIMAL(3,2) NOT NULL,
                       kc_development DECIMAL(3,2) NOT NULL,
                       kc_mid DECIMAL(3,2) NOT NULL,
                       kc_late DECIMAL(3,2) NOT NULL,
                       max_root_depth_m DECIMAL(4,2) NOT NULL,
                       allowable_depletion DECIMAL(3,2) NOT NULL
);

CREATE TABLE soils (
                       id BIGINT AUTO_INCREMENT PRIMARY KEY,
                       soil_type VARCHAR(50) NOT NULL UNIQUE,
                       field_capacity DECIMAL(4,3) NOT NULL,
                       permanent_wilting_point DECIMAL(4,3) NOT NULL,
                       saturation DECIMAL(4,3) NOT NULL,
                       water_holding_capacity_mm_per_m DECIMAL(6,1) NOT NULL
);

INSERT INTO crops (name, crop_type, kc_initial, kc_development, kc_mid, kc_late, max_root_depth_m, allowable_depletion) VALUES
                                                                                                                            ('Tomato',    'VEGETABLE', 0.60, 0.88, 1.15, 0.80, 1.00, 0.40),
                                                                                                                            ('Zucchini',  'VEGETABLE', 0.50, 0.73, 0.95, 0.75, 0.80, 0.50),
                                                                                                                            ('Blueberry', 'FRUIT',     0.30, 0.68, 1.05, 0.50, 0.90, 0.50),
                                                                                                                            ('Wheat',     'CEREAL',    0.30, 0.73, 1.15, 0.35, 1.20, 0.55),
                                                                                                                            ('Maize',     'CEREAL',    0.30, 0.75, 1.20, 0.35, 1.20, 0.55),
                                                                                                                            ('Onion',     'VEGETABLE', 0.70, 0.88, 1.05, 0.75, 0.40, 0.30);

INSERT INTO soils (soil_type, field_capacity, permanent_wilting_point, saturation, water_holding_capacity_mm_per_m) VALUES
                                                                                                                        ('SAND',       0.120, 0.045, 0.400,  75.0),
                                                                                                                        ('SANDY_LOAM', 0.230, 0.110, 0.450, 120.0),
                                                                                                                        ('LOAM',       0.250, 0.120, 0.460, 130.0),
                                                                                                                        ('SILT_LOAM',  0.290, 0.150, 0.480, 140.0),
                                                                                                                        ('CLAY_LOAM',  0.320, 0.190, 0.480, 130.0),
                                                                                                                        ('CLAY',       0.360, 0.220, 0.500, 140.0);