package com.smartirrigation.report.controller;

import com.smartirrigation.report.dto.ReportDtos.*;
import com.smartirrigation.report.service.WeeklyReportService;
import jakarta.validation.Valid;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;
import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
public class WeeklyReportController {

    private final WeeklyReportService service;

    public WeeklyReportController(WeeklyReportService service) {
        this.service = service;
    }

    /** What the Python AI backend polls: statistics waiting for a narrative. */
    @GetMapping("/api/reports/weekly/pending")
    public List<WeeklyReportResponse> pending(@AuthenticationPrincipal Jwt jwt) {
        return service.pending(userId(jwt));
    }

    @GetMapping("/api/farms/{farmId}/reports/weekly")
    public List<WeeklyReportResponse> list(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.list(userId(jwt), farmId);
    }

    @GetMapping("/api/farms/{farmId}/reports/weekly/latest")
    public WeeklyReportResponse latest(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.latest(userId(jwt), farmId);
    }

    @GetMapping("/api/farms/{farmId}/reports/weekly/{id}")
    public WeeklyReportResponse get(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                    @PathVariable Long id) {
        return service.get(userId(jwt), farmId, id);
    }

    /** weekStart optional (any date; snapped to Monday). Default: last full week. */
    @PostMapping("/api/farms/{farmId}/reports/weekly/generate")
    @ResponseStatus(HttpStatus.CREATED)
    public WeeklyReportResponse generate(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                         @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate weekStart) {
        return service.generateOnDemand(userId(jwt), farmId, weekStart);
    }

    /** The Python service stores the AI-written narrative here. */
    @PutMapping("/api/farms/{farmId}/reports/weekly/{id}/narrative")
    public WeeklyReportResponse narrative(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                          @PathVariable Long id, @Valid @RequestBody NarrativeRequest request) {
        return service.storeNarrative(userId(jwt), farmId, id, request);
    }
}
