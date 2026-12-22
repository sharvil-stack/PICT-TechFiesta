package com.smartirrigation.allocation;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}/irrigation/allocation")
public class AllocationController {

    private final WaterAllocationService service;

    public AllocationController(WaterAllocationService service) {
        this.service = service;
    }

    /** availableLitres is optional; default is the farm's configured available water. */
    @GetMapping
    public WaterAllocationService.Plan plan(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                            @RequestParam(required = false) BigDecimal availableLitres) {
        return service.plan(userId(jwt), farmId, availableLitres);
    }
}
