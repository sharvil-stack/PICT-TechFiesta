package com.smartirrigation.crop.controller;

import com.smartirrigation.crop.dto.CropRequest;
import com.smartirrigation.crop.dto.CropResponse;
import com.smartirrigation.crop.service.CropService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/** Reading is open to any logged-in user; POST, PUT and DELETE need the ADMIN role (see SecurityConfig). */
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

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public CropResponse create(@Valid @RequestBody CropRequest request) {
        return cropService.create(request);
    }

    @PutMapping("/{id}")
    public CropResponse update(@PathVariable Long id, @Valid @RequestBody CropRequest request) {
        return cropService.update(id, request);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable Long id) {
        cropService.delete(id);
    }
}