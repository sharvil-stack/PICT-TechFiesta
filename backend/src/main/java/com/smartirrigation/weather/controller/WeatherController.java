package com.smartirrigation.weather.controller;

import com.smartirrigation.weather.dto.WeatherDtos.*;
import com.smartirrigation.weather.service.WeatherService;
import jakarta.validation.Valid;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}/weather")
public class WeatherController {

    private final WeatherService service;

    public WeatherController(WeatherService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ObservationResponse record(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                      @Valid @RequestBody ObservationRequest request) {
        return service.record(userId(jwt), farmId, request);
    }

    @GetMapping("/latest")
    public ObservationResponse latest(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.latest(userId(jwt), farmId);
    }

    @GetMapping
    public List<ObservationResponse> history(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant from,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant to,
                                             @RequestParam(defaultValue = "200") int limit) {
        return service.history(userId(jwt), farmId, from, to, limit);
    }

    @PutMapping("/forecast")
    public List<ForecastResponse> storeForecast(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                                @Valid @RequestBody ForecastRequest request) {
        return service.storeForecast(userId(jwt), farmId, request);
    }

    @GetMapping("/forecast")
    public List<ForecastResponse> forecast(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.forecast(userId(jwt), farmId);
    }

    @PostMapping("/simulate")
    @ResponseStatus(HttpStatus.CREATED)
    public ObservationResponse simulate(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.simulate(userId(jwt), farmId);
    }
}
