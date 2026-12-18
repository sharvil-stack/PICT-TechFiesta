package com.smartirrigation.crop.controller;

import com.smartirrigation.crop.dto.CropResponse;
import com.smartirrigation.crop.service.CropService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/crops")
public class CropController {

    private final CropService cropService;

    public CropController(CropService cropService) {
        this.cropService = cropService;
    }

    @GetMapping
    public List<CropResponse> list() {
        return cropService.list();
    }
}