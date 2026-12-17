package com.smartirrigation.zone.service;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.repository.FarmRepository;
import com.smartirrigation.zone.dto.ZoneRequest;
import com.smartirrigation.zone.dto.ZoneResponse;
import com.smartirrigation.zone.entity.Zone;
import com.smartirrigation.zone.repository.ZoneRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class ZoneService {

    private final ZoneRepository zones;
    private final FarmRepository farms;

    public ZoneService(ZoneRepository zones, FarmRepository farms) {
        this.zones = zones;
        this.farms = farms;
    }

    public ZoneResponse create(Long ownerId, Long farmId, ZoneRequest request) {
        checkOwner(ownerId, farmId);
        return ZoneResponse.from(zones.save(new Zone(farmId, request)));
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
        zone.update(request);
        return ZoneResponse.from(zones.save(zone));
    }

    public void delete(Long ownerId, Long farmId, Long zoneId) {
        zones.delete(find(ownerId, farmId, zoneId));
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