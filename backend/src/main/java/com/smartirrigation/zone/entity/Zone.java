package com.smartirrigation.zone.entity;

import com.smartirrigation.zone.dto.ZoneRequest;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.math.BigDecimal;

@Entity
@Table(name = "zones")
public class Zone {

    public enum GrowthStage { INITIAL, DEVELOPMENT, MID_SEASON, LATE_SEASON }

    public enum Status { ACTIVE, INACTIVE }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long farmId;
    private String name;
    @Column(name = "area_m2")
    private BigDecimal areaM2;
    private String crop;
    private String soilType;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private GrowthStage growthStage;
    @Column(name = "root_depth_m")
    private BigDecimal rootDepthM;
    private BigDecimal irrigationEfficiency;
    private String pumpId;
    private String valveId;
    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Status status;

    protected Zone() {
    }

    public Zone(Long farmId, ZoneRequest request, String crop, String soilType) {
        this.farmId = farmId;
        update(request, crop, soilType);
    }

    public void update(ZoneRequest request, String crop, String soilType) {
        this.name = request.name();
        this.areaM2 = request.areaM2();
        this.crop = crop;
        this.soilType = soilType;
        this.growthStage = request.growthStage();
        this.rootDepthM = request.rootDepthM();
        this.irrigationEfficiency = request.irrigationEfficiency();
        this.pumpId = request.pumpId();
        this.valveId = request.valveId();
        this.status = request.status();
    }

    public Long getId() { return id; }
    public Long getFarmId() { return farmId; }
    public String getName() { return name; }
    public BigDecimal getAreaM2() { return areaM2; }
    public String getCrop() { return crop; }
    public String getSoilType() { return soilType; }
    public GrowthStage getGrowthStage() { return growthStage; }
    public BigDecimal getRootDepthM() { return rootDepthM; }
    public BigDecimal getIrrigationEfficiency() { return irrigationEfficiency; }
    public String getPumpId() { return pumpId; }
    public String getValveId() { return valveId; }
    public Status getStatus() { return status; }
}