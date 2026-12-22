package com.smartirrigation.zone.service;

import com.smartirrigation.crop.entity.Crop;
import com.smartirrigation.crop.repository.CropRepository;
import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.soil.entity.Soil;
import com.smartirrigation.soil.repository.SoilRepository;
import com.smartirrigation.zone.dto.ZoneRequest;
import com.smartirrigation.zone.dto.ZoneResponse;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@Service
public class ZoneService {

    private final ZoneRepository zones;
    private final FarmRepository farms;
    private final CropRepository crops;
    private final SoilRepository soils;

    public ZoneService(ZoneRepository zones, FarmRepository farms, CropRepository crops, SoilRepository soils) {
        this.zones = zones;
        this.farms = farms;
        this.crops = crops;
        this.soils = soils;
    }

    public ZoneResponse create(Long ownerId, Long farmId, ZoneRequest request) {
        checkOwner(ownerId, farmId);
        Zone zone = new Zone(farmId, request, cropName(request), soilName(request));
        return ZoneResponse.from(zones.save(zone));
    }

    public List<ZoneResponse> list(Long ownerId, Long farmId) {
        checkOwner(ownerId, farmId);
        return zones.findByFarmId(farmId).stream().map(ZoneResponse::from).toList();
    }

    public ZoneResponse get(Long ownerId, Long farmId, Long zoneId) {
        return ZoneResponse.from(find(ownerId, farmId, zoneId));
    }

    public ZoneResponse update(Long ownerId, Long farmId, Long zoneId, ZoneRequest request) {
        Zone zone = find(ownerId, farmId, zoneId);
        zone.update(request, cropName(request), soilName(request));
        return ZoneResponse.from(zones.save(zone));
    }

    public void delete(Long ownerId, Long farmId, Long zoneId) {
        zones.delete(find(ownerId, farmId, zoneId));
    }

    // Returns the catalogue's spelling, so "tomato" is stored as "Tomato".
    private String cropName(ZoneRequest request) {
        return crops.findByNameIgnoreCase(request.crop())
                .map(Crop::getName)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Unknown crop: " + request.crop() + " (see GET /api/crops)"));
    }

    private String soilName(ZoneRequest request) {
        return soils.findBySoilTypeIgnoreCase(request.soilType())
                .map(Soil::getSoilType)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Unknown soil type: " + request.soilType() + " (see GET /api/soils)"));
    }

    private void checkOwner(Long ownerId, Long farmId) {
        if (farms.findByIdAndOwnerId(farmId, ownerId).isEmpty()) {
            throw new ResourceNotFoundException("Farm not found");
        }
    }

    private Zone find(Long ownerId, Long farmId, Long zoneId) {
        checkOwner(ownerId, farmId);
        return zones.findByIdAndFarmId(zoneId, farmId)
                .orElseThrow(() -> new ResourceNotFoundException("Zone not found"));
    }
}