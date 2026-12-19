package com.smartirrigation.control.controller;

import com.smartirrigation.control.service.RecommendationService;
import com.smartirrigation.history.dto.HistoryDtos.RecommendationRecordResponse;
import com.smartirrigation.history.dto.HistoryDtos.SubmitRecommendationRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}/irrigation/recommendations")
public class RecommendationHistoryController {

    private final RecommendationService service;

    public RecommendationHistoryController(RecommendationService service) {
        this.service = service;
    }

    @GetMapping
    public List<RecommendationRecordResponse> list(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                                   @RequestParam(defaultValue = "50") int limit) {
        return service.list(userId(jwt), farmId, limit);
    }

    /** For the Python AI service: stores a PENDING suggestion. It can never start irrigation by itself. */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public RecommendationRecordResponse submit(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                               @Valid @RequestBody SubmitRecommendationRequest request) {
        return service.submit(userId(jwt), farmId, request);
    }

    @PostMapping("/{id}/approve")
    public RecommendationRecordResponse approve(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                                @PathVariable Long id) {
        return service.approve(userId(jwt), farmId, id);
    }

    @PostMapping("/{id}/reject")
    public RecommendationRecordResponse reject(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                               @PathVariable Long id) {
        return service.reject(userId(jwt), farmId, id);
    }
}
