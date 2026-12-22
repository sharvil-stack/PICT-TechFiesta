-- Crops common in Maharashtra that the first catalogue lacked (FAO-56 Kc values; kc_development is the
-- mid-point of kc_initial and kc_mid, the same convention as the rows in V5). Safe to re-run.
INSERT IGNORE INTO crops (name, crop_type, kc_initial, kc_development, kc_mid, kc_late, max_root_depth_m, allowable_depletion) VALUES
    ('Sugarcane', 'CASH_CROP', 0.40, 0.83, 1.25, 0.75, 1.20, 0.65),
    ('Cotton',    'CASH_CROP', 0.35, 0.77, 1.18, 0.60, 1.20, 0.65),
    ('Soybean',   'LEGUME',    0.40, 0.78, 1.15, 0.50, 0.90, 0.50),
    ('Grapes',    'FRUIT',     0.30, 0.58, 0.85, 0.45, 1.50, 0.35),
    ('Chickpea',  'LEGUME',    0.40, 0.70, 1.00, 0.35, 0.80, 0.50);
