package com.smartirrigation.sensor.controller;

import com.smartirrigation.sensor.dto.SensorDtos.*;
import com.smartirrigation.sensor.service.SensorService;
import jakarta.validation.Valid;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}")
public class SensorController {

    private final SensorService service;

    public SensorController(SensorService service) {
        this.service = service;
    }

    @PostMapping("/zones/{zoneId}/sensors")
    @ResponseStatus(HttpStatus.CREATED)
    public SensorResponse register(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                   @PathVariable Long zoneId, @Valid @RequestBody SensorRequest request) {
        return service.register(userId(jwt), farmId, zoneId, request);
    }

    @GetMapping("/zones/{zoneId}/sensors")
    public List<SensorResponse> list(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                     @PathVariable Long zoneId) {
        return service.list(userId(jwt), farmId, zoneId);
    }

    @PostMapping("/zones/{zoneId}/sensors/readings")
    @ResponseStatus(HttpStatus.CREATED)
    public ReadingResponse save(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                @PathVariable Long zoneId, @Valid @RequestBody ReadingRequest request) {
        return service.save(userId(jwt), farmId, zoneId, request);
    }

    @GetMapping("/zones/{zoneId}/sensors/readings/latest")
    public ResponseEntity<ReadingResponse> latest(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                                  @PathVariable Long zoneId) {
        return service.latest(userId(jwt), farmId, zoneId).map(ResponseEntity::ok)
                .orElse(ResponseEntity.noContent().build());
    }

    @GetMapping("/zones/{zoneId}/sensors/readings")
    public List<ReadingResponse> history(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                         @PathVariable Long zoneId,
                                         @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant from,
                                         @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant to,
                                         @RequestParam(defaultValue = "200") int limit) {
        return service.history(userId(jwt), farmId, zoneId, from, to, limit);
    }

    @PostMapping("/zones/{zoneId}/sensors/readings/simulate")
    @ResponseStatus(HttpStatus.CREATED)
    public ReadingResponse simulate(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                    @PathVariable Long zoneId) {
        return service.simulate(userId(jwt), farmId, zoneId);
    }

    /** Zone-wise latest readings plus connectivity/health for the whole farm. */
    @GetMapping("/sensors/overview")
    public List<ZoneHealth> overview(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.farmOverview(userId(jwt), farmId);
    }
}
