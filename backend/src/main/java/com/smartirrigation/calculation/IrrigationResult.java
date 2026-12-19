package com.smartirrigation.calculation;

import java.math.BigDecimal;

public record IrrigationResult(
        BigDecimal etcMm,
        BigDecimal effectiveRainfallMm,
        BigDecimal totalAvailableWaterMm,
        BigDecimal readilyAvailableWaterMm,
        BigDecimal currentDepletionMm,
        BigDecimal projectedDepletionMm,
        boolean irrigationNeeded,
        BigDecimal netIrrigationMm,
        BigDecimal grossIrrigationMm,
        BigDecimal volumeM3,
        BigDecimal volumeLitres,
        BigDecimal estimatedDurationMinutes,
        Priority priority) {
}
