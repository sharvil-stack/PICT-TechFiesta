package com.smartirrigation.farm.controller;

import com.smartirrigation.farm.dto.FarmRequest;
import com.smartirrigation.farm.dto.FarmResponse;
import com.smartirrigation.farm.service.FarmService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/farms")
public class FarmController {

    private final FarmService farmService;

    public FarmController(FarmService farmService) {
        this.farmService = farmService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public FarmResponse create(@AuthenticationPrincipal Jwt jwt, @Valid @RequestBody FarmRequest request) {
        return farmService.create(userId(jwt), request);
    }

    @GetMapping
    public List<FarmResponse> list(@AuthenticationPrincipal Jwt jwt) {
        return farmService.list(userId(jwt));
    }

    @GetMapping("/{farmId}")
    public FarmResponse get(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return farmService.get(userId(jwt), farmId);
    }

    @PutMapping("/{farmId}")
    public FarmResponse update(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                               @Valid @RequestBody FarmRequest request) {
        return farmService.update(userId(jwt), farmId, request);
    }

    @DeleteMapping("/{farmId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        farmService.delete(userId(jwt), farmId);
    }

    private Long userId(Jwt jwt) {
        return Long.valueOf(jwt.getSubject());
    }
}