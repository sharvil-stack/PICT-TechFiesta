package com.smartirrigation.crop.service;

import com.smartirrigation.crop.dto.CropRequest;
import com.smartirrigation.crop.dto.CropResponse;
import com.smartirrigation.crop.entity.Crop;
import com.smartirrigation.crop.repository.CropRepository;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@Service
public class CropService {

    private final CropRepository crops;
    private final ZoneRepository zones;

    public CropService(CropRepository crops, ZoneRepository zones) {
        this.crops = crops;
        this.zones = zones;
    }

    public List<CropResponse> list() {
        return crops.findAll().stream().map(CropResponse::from).toList();
    }

    public CropResponse create(CropRequest request) {
        if (crops.findByNameIgnoreCase(request.name()).isPresent()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Crop already exists");
        }
        return CropResponse.from(crops.save(new Crop(request)));
    }

    public CropResponse update(Long id, CropRequest request) {
        Crop crop = find(id);
        if (!crop.getName().equalsIgnoreCase(request.name())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Crop name cannot be changed");
        }
        crop.update(request);
        return CropResponse.from(crops.save(crop));
    }

    public void delete(Long id) {
        Crop crop = find(id);
        if (zones.existsByCropIgnoreCase(crop.getName())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Crop is used by existing zones");
        }
        crops.delete(crop);
    }

    private Crop find(Long id) {
        return crops.findById(id).orElseThrow(() -> new ResourceNotFoundException("Crop not found"));
    }
}