package com.smartirrigation.irrigation.controller;

import com.smartirrigation.calculation.IrrigationCalculationService;
import com.smartirrigation.calculation.ZoneCalculation;
import com.smartirrigation.irrigation.dto.RecommendationResponse;
import com.smartirrigation.irrigation.dto.RecommendationResponse.Priority;
import com.smartirrigation.irrigation.dto.RecommendationResponse.Zone;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

/**
 * Same path and response shape as the earlier mock, now backed by the calculation engine and
 * secured. Zones that need no water, or have no sensor data, are listed with 0 L required.
 * Read-only: a recommendation never starts irrigation.
 */
@RestController
@RequestMapping("/api/irrigation/recommendations")
public class RecommendationController {

    private final IrrigationCalculationService calculations;

    public RecommendationController(IrrigationCalculationService calculations) {
        this.calculations = calculations;
    }

    @GetMapping("/{farmId}")
    public RecommendationResponse get(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        List<Zone> zones = calculations.calculateFarm(userId(jwt), farmId).stream()
                .map(c -> new Zone(c.zoneId(), c.crop(), c.soilMoisturePct(),
                        Priority.valueOf(c.priority().name()),
                        c.status() == ZoneCalculation.Status.IRRIGATE ? c.requiredLitres() : java.math.BigDecimal.ZERO))
                .toList();
        return new RecommendationResponse(farmId, zones);
    }
}
