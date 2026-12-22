package com.smartirrigation.calculation;

import java.math.BigDecimal;

/**
 * Everything the deterministic engine needs for one zone and one day.
 * Moisture / capacity values are volumetric fractions (0.25 = 25 %).
 */
public record IrrigationInput(
        BigDecimal et0Mm,
        BigDecimal kc,
        BigDecimal rainfallMm,
        BigDecimal soilMoisture,
        BigDecimal fieldCapacity,
        BigDecimal wiltingPoint,
        BigDecimal rootDepthM,
        BigDecimal allowableDepletion,
        BigDecimal irrigationEfficiency,
        BigDecimal areaM2,
        BigDecimal flowRateLpm) {
}
