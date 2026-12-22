package com.smartirrigation.zone.controller;

import com.smartirrigation.zone.dto.ZoneRequest;
import com.smartirrigation.zone.dto.ZoneResponse;
import com.smartirrigation.zone.service.ZoneService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/farms/{farmId}/zones")
public class ZoneController {

    private final ZoneService zoneService;

    public ZoneController(ZoneService zoneService) {
        this.zoneService = zoneService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ZoneResponse create(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                               @Valid @RequestBody ZoneRequest request) {
        return zoneService.create(userId(jwt), farmId, request);
    }

    @GetMapping
    public List<ZoneResponse> list(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return zoneService.list(userId(jwt), farmId);
    }

    @GetMapping("/{zoneId}")
    public ZoneResponse get(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                            @PathVariable Long zoneId) {
        return zoneService.get(userId(jwt), farmId, zoneId);
    }

    @PutMapping("/{zoneId}")
    public ZoneResponse update(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                               @PathVariable Long zoneId, @Valid @RequestBody ZoneRequest request) {
        return zoneService.update(userId(jwt), farmId, zoneId, request);
    }

    @DeleteMapping("/{zoneId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                       @PathVariable Long zoneId) {
        zoneService.delete(userId(jwt), farmId, zoneId);
    }

    private Long userId(Jwt jwt) {
        return Long.valueOf(jwt.getSubject());
    }
}