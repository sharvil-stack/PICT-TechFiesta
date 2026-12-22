package com.smartirrigation.calculation;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}/irrigation/calculation")
public class CalculationController {

    private final IrrigationCalculationService service;

    public CalculationController(IrrigationCalculationService service) {
        this.service = service;
    }

    @GetMapping
    public List<ZoneCalculation> farm(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.calculateFarm(userId(jwt), farmId);
    }

    @GetMapping("/zones/{zoneId}")
    public ZoneCalculation zone(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                @PathVariable Long zoneId) {
        return service.calculateZone(userId(jwt), farmId, zoneId);
    }
}
