package com.smartirrigation.crop.entity;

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