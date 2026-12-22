package com.smartirrigation.crop.entity;

import com.smartirrigation.crop.dto.CropRequest;
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "crops")
public class Crop {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String name;
    private String cropType;
    private BigDecimal kcInitial;
    private BigDecimal kcDevelopment;
    private BigDecimal kcMid;
    private BigDecimal kcLate;
    @Column(name = "max_root_depth_m")
    private BigDecimal maxRootDepthM;
    private BigDecimal allowableDepletion;

    protected Crop() {
    }

    public Crop(CropRequest request) {
        this.name = request.name();
        update(request);
    }

    public void update(CropRequest request) {
        this.cropType = request.cropType();
        this.kcInitial = request.kcInitial();
        this.kcDevelopment = request.kcDevelopment();
        this.kcMid = request.kcMid();
        this.kcLate = request.kcLate();
        this.maxRootDepthM = request.maxRootDepthM();
        this.allowableDepletion = request.allowableDepletion();
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getCropType() { return cropType; }
    public BigDecimal getKcInitial() { return kcInitial; }
    public BigDecimal getKcDevelopment() { return kcDevelopment; }
    public BigDecimal getKcMid() { return kcMid; }
    public BigDecimal getKcLate() { return kcLate; }
    public BigDecimal getMaxRootDepthM() { return maxRootDepthM; }
    public BigDecimal getAllowableDepletion() { return allowableDepletion; }
}