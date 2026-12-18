package com.smartirrigation.soil.service;

import com.smartirrigation.soil.dto.SoilResponse;
import com.smartirrigation.soil.repository.SoilRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SoilService {

    private final SoilRepository soils;

    public SoilService(SoilRepository soils) {
        this.soils = soils;
    }

    public List<SoilResponse> list() {
        return soils.findAll().stream().map(SoilResponse::from).toList();
    }
}