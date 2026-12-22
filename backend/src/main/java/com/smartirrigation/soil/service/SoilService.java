package com.smartirrigation.soil.service;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.soil.dto.SoilRequest;
import com.smartirrigation.soil.dto.SoilResponse;
import com.smartirrigation.soil.entity.Soil;
import com.smartirrigation.soil.repository.SoilRepository;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@Service
public class SoilService {

    private final SoilRepository soils;
    private final ZoneRepository zones;

    public SoilService(SoilRepository soils, ZoneRepository zones) {
        this.soils = soils;
        this.zones = zones;
    }

    public List<SoilResponse> list() {
        return soils.findAll().stream().map(SoilResponse::from).toList();
    }

    public SoilResponse create(SoilRequest request) {
        checkValues(request);
        if (soils.findBySoilTypeIgnoreCase(request.soilType()).isPresent()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Soil type already exists");
        }
        return SoilResponse.from(soils.save(new Soil(request)));
    }

    public SoilResponse update(Long id, SoilRequest request) {
        checkValues(request);
        Soil soil = find(id);
        if (!soil.getSoilType().equalsIgnoreCase(request.soilType())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Soil type name cannot be changed");
        }
        soil.update(request);
        return SoilResponse.from(soils.save(soil));
    }

    public void delete(Long id) {
        Soil soil = find(id);
        if (zones.existsBySoilTypeIgnoreCase(soil.getSoilType())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Soil type is used by existing zones");
        }
        soils.delete(soil);
    }

    // Wilting point < field capacity < saturation, or the water maths makes no sense.
    private void checkValues(SoilRequest r) {
        if (r.permanentWiltingPoint().compareTo(r.fieldCapacity()) >= 0
                || r.fieldCapacity().compareTo(r.saturation()) >= 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Wilting point must be below field capacity, and field capacity below saturation");
        }
    }

    private Soil find(Long id) {
        return soils.findById(id).orElseThrow(() -> new ResourceNotFoundException("Soil type not found"));
    }
}