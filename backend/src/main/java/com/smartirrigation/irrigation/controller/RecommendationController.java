package com.smartirrigation.irrigation.controller;

import com.smartirrigation.irrigation.dto.RecommendationResponse;
import com.smartirrigation.irrigation.dto.RecommendationResponse.Priority;
import com.smartirrigation.irrigation.dto.RecommendationResponse.Zone;
import jakarta.validation.constraints.Positive;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;
import java.util.List;

/** MOCK data until the calculation engine is built. */
@RestController
@RequestMapping("/api/irrigation/recommendations")
public class RecommendationController {

    @GetMapping("/{farmId}")
    public ResponseEntity<RecommendationResponse> get(@PathVariable @Positive Long farmId) {
        Zone zone = new Zone(101L, "Tomato", new BigDecimal("24.5"), Priority.HIGH, new BigDecimal("500"));
        return ResponseEntity.ok()
                .header("X-Data-Source", "MOCK")
                .body(new RecommendationResponse(farmId, List.of(zone)));
    }
}