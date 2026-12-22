package com.smartirrigation.zone.dto;

import com.smartirrigation.zone.entity.Zone;
import java.math.BigDecimal;

public record ZoneResponse(Long id, Long farmId, String name, BigDecimal areaM2, String crop,
                           String soilType, Zone.GrowthStage growthStage, BigDecimal rootDepthM,
                           BigDecimal irrigationEfficiency, String pumpId, String valveId,
                           Zone.Status status) {

    public static ZoneResponse from(Zone z) {
        return new ZoneResponse(z.getId(), z.getFarmId(), z.getName(), z.getAreaM2(), z.getCrop(),
                z.getSoilType(), z.getGrowthStage(), z.getRootDepthM(), z.getIrrigationEfficiency(),
                z.getPumpId(), z.getValveId(), z.getStatus());
    }
}
