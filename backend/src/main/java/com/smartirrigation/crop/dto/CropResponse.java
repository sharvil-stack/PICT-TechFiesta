package com.smartirrigation.crop.dto;

import com.smartirrigation.crop.entity.Crop;
import java.math.BigDecimal;

public record CropResponse(Long id, String name, String cropType, BigDecimal kcInitial,
                           BigDecimal kcDevelopment, BigDecimal kcMid, BigDecimal kcLate,
                           BigDecimal maxRootDepthM, BigDecimal allowableDepletion) {

    public static CropResponse from(Crop c) {
        return new CropResponse(c.getId(), c.getName(), c.getCropType(), c.getKcInitial(),
                c.getKcDevelopment(), c.getKcMid(), c.getKcLate(),
                c.getMaxRootDepthM(), c.getAllowableDepletion());
    }
}