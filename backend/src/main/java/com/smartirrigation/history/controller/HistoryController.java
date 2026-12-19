package com.smartirrigation.history.controller;

import com.smartirrigation.history.dto.HistoryDtos.*;
import com.smartirrigation.history.service.AnalyticsService;
import com.smartirrigation.history.service.AnalyticsService.Granularity;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}")
public class HistoryController {

    private final AnalyticsService service;

    public HistoryController(AnalyticsService service) {
        this.service = service;
    }

    @GetMapping("/irrigation/events")
    public List<EventResponse> events(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                      @RequestParam(required = false) Long zoneId,
                                      @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant from,
                                      @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) Instant to,
                                      @RequestParam(defaultValue = "100") int limit) {
        return service.eventHistory(userId(jwt), farmId, zoneId, from, to, limit);
    }

    @GetMapping("/analytics/water/daily")
    public UsageSummary daily(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                              @RequestParam(defaultValue = "7") int days) {
        return service.usage(userId(jwt), farmId, Granularity.DAILY, days);
    }

    @GetMapping("/analytics/water/weekly")
    public UsageSummary weekly(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                               @RequestParam(defaultValue = "8") int weeks) {
        return service.usage(userId(jwt), farmId, Granularity.WEEKLY, weeks);
    }

    @GetMapping("/analytics/water/monthly")
    public UsageSummary monthly(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                @RequestParam(defaultValue = "6") int months) {
        return service.usage(userId(jwt), farmId, Granularity.MONTHLY, months);
    }

    @GetMapping("/analytics/water/zones")
    public List<ZoneUsage> zones(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                 @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
                                 @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        return service.zoneUsage(userId(jwt), farmId, from, to);
    }
}
