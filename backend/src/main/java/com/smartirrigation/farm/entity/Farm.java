package com.smartirrigation.farm.entity;

import com.smartirrigation.farm.dto.FarmRequest;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "farms")
public class Farm {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private Long ownerId;
    private String name;
    private String location;
    @Column(name = "total_area_m2")
    private BigDecimal totalAreaM2;
    private String waterSource;
    private BigDecimal availableWaterLitres;
    private Instant createdAt;
    private Instant updatedAt;

    protected Farm() {
    }

    public Farm(Long ownerId, FarmRequest request) {
        this.ownerId = ownerId;
        this.createdAt = Instant.now();
        update(request);
    }

    public void update(FarmRequest request) {
        this.name = request.name();
        this.location = request.location();
        this.totalAreaM2 = request.totalAreaM2();
        this.waterSource = request.waterSource();
        this.availableWaterLitres = request.availableWaterLitres();
        this.updatedAt = Instant.now();
    }

    public Long getId() { return id; }
    public Long getOwnerId() { return ownerId; }
    public String getName() { return name; }
    public String getLocation() { return location; }
    public BigDecimal getTotalAreaM2() { return totalAreaM2; }
    public String getWaterSource() { return waterSource; }
    public BigDecimal getAvailableWaterLitres() { return availableWaterLitres; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
