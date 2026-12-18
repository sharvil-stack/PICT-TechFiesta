package com.smartirrigation.crop.service;

import com.smartirrigation.crop.dto.CropResponse;
import com.smartirrigation.crop.repository.CropRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class CropService {

    private final CropRepository crops;

    public CropService(CropRepository crops) {
        this.crops = crops;
    }

    public List<CropResponse> list() {
        return crops.findAll().stream().map(CropResponse::from).toList();
    }
}