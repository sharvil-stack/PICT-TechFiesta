package com.smartirrigation.soil.entity;

import com.smartirrigation.soil.dto.SoilRequest;
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "soils")
public class Soil {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String soilType;
    private BigDecimal fieldCapacity;
    private BigDecimal permanentWiltingPoint;
    private BigDecimal saturation;
    @Column(name = "water_holding_capacity_mm_per_m")
    private BigDecimal waterHoldingCapacityMmPerM;

    protected Soil() {
    }

    public Soil(SoilRequest request) {
        this.soilType = request.soilType();
        update(request);
    }

    public void update(SoilRequest request) {
        this.fieldCapacity = request.fieldCapacity();
        this.permanentWiltingPoint = request.permanentWiltingPoint();
        this.saturation = request.saturation();
        this.waterHoldingCapacityMmPerM = request.waterHoldingCapacityMmPerM();
    }

    public Long getId() { return id; }
    public String getSoilType() { return soilType; }
    public BigDecimal getFieldCapacity() { return fieldCapacity; }
    public BigDecimal getPermanentWiltingPoint() { return permanentWiltingPoint; }
    public BigDecimal getSaturation() { return saturation; }
    public BigDecimal getWaterHoldingCapacityMmPerM() { return waterHoldingCapacityMmPerM; }
}