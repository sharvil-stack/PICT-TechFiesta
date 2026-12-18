package com.smartirrigation.soil.dto;

import com.smartirrigation.soil.entity.Soil;
import java.math.BigDecimal;

public record SoilResponse(Long id, String soilType, BigDecimal fieldCapacity,
                           BigDecimal permanentWiltingPoint, BigDecimal saturation,
                           BigDecimal waterHoldingCapacityMmPerM) {

    public static SoilResponse from(Soil s) {
        return new SoilResponse(s.getId(), s.getSoilType(), s.getFieldCapacity(),
                s.getPermanentWiltingPoint(), s.getSaturation(), s.getWaterHoldingCapacityMmPerM());
    }
}
