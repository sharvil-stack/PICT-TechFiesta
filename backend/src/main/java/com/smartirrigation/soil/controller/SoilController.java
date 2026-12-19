package com.smartirrigation.soil.controller;

import com.smartirrigation.soil.dto.SoilRequest;
import com.smartirrigation.soil.dto.SoilResponse;
import com.smartirrigation.soil.service.SoilService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/** Reading is open to any logged-in user; POST, PUT and DELETE need the ADMIN role (see SecurityConfig). */
@RestController
@RequestMapping("/api/soils")
public class SoilController {

    private final SoilService soilService;

    public SoilController(SoilService soilService) {
        this.soilService = soilService;
    }

    @GetMapping
    public List<SoilResponse> list() {
        return soilService.list();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public SoilResponse create(@Valid @RequestBody SoilRequest request) {
        return soilService.create(request);
    }

    @PutMapping("/{id}")
    public SoilResponse update(@PathVariable Long id, @Valid @RequestBody SoilRequest request) {
        return soilService.update(id, request);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable Long id) {
        soilService.delete(id);
    }
}