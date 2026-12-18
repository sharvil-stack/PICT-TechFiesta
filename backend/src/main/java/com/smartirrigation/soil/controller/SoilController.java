package com.smartirrigation.soil.controller;

import com.smartirrigation.soil.dto.SoilResponse;
import com.smartirrigation.soil.service.SoilService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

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
}