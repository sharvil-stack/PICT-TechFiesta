package com.smartirrigation.schedule.controller;

import com.smartirrigation.schedule.dto.ScheduleDtos.*;
import com.smartirrigation.schedule.service.ScheduleService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import java.util.List;

import static com.smartirrigation.common.AuthUtil.userId;

@RestController
@RequestMapping("/api/farms/{farmId}/schedules")
public class ScheduleController {

    private final ScheduleService service;

    public ScheduleController(ScheduleService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ScheduleResponse create(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                   @Valid @RequestBody ScheduleRequest request) {
        return service.create(userId(jwt), farmId, request);
    }

    @GetMapping
    public List<ScheduleResponse> list(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId) {
        return service.list(userId(jwt), farmId);
    }

    @PutMapping("/{id}")
    public ScheduleResponse update(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId,
                                   @PathVariable Long id, @Valid @RequestBody ScheduleRequest request) {
        return service.update(userId(jwt), farmId, id, request);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal Jwt jwt, @PathVariable Long farmId, @PathVariable Long id) {
        service.delete(userId(jwt), farmId, id);
    }
}
