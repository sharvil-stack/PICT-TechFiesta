package com.smartirrigation.farm.service;

import com.smartirrigation.exception.ResourceNotFoundException;
import com.smartirrigation.farm.dto.FarmRequest;
import com.smartirrigation.farm.dto.FarmResponse;
import com.smartirrigation.farm.entity.Farm;
import com.smartirrigation.farm.repository.FarmRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class FarmService {

    private final FarmRepository farms;

    public FarmService(FarmRepository farms) {
        this.farms = farms;
    }

    public FarmResponse create(Long ownerId, FarmRequest request) {
        return FarmResponse.from(farms.save(new Farm(ownerId, request)));
    }

    public List<FarmResponse> list(Long ownerId) {
        return farms.findByOwnerId(ownerId).stream().map(FarmResponse::from).toList();
    }

    public FarmResponse get(Long ownerId, Long farmId) {
        return FarmResponse.from(findOwned(ownerId, farmId));
    }

    public FarmResponse update(Long ownerId, Long farmId, FarmRequest request) {
        Farm farm = findOwned(ownerId, farmId);
        farm.update(request);
        return FarmResponse.from(farms.save(farm));
    }

    public void delete(Long ownerId, Long farmId) {
        farms.delete(findOwned(ownerId, farmId));
    }

    private Farm findOwned(Long ownerId, Long farmId) {
        return farms.findByIdAndOwnerId(farmId, ownerId)
                .orElseThrow(() -> new ResourceNotFoundException("Farm not found"));
    }
}