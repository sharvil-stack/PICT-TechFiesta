package com.smartirrigation.user.entity;

import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.time.Instant;

@Entity
@Table(name = "users")
public class User {

    public enum Role { FARMER, ADMIN }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private String fullName;
    private String email;
    private String passwordHash;

    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    private Role role;

    private String preferredLanguage;
    private Instant createdAt;

    protected User() {
    }

    public User(String fullName, String email, String passwordHash, String preferredLanguage) {
        this.fullName = fullName;
        this.email = email;
        this.passwordHash = passwordHash;
        this.preferredLanguage = preferredLanguage;
        this.role = Role.FARMER;
        this.createdAt = Instant.now();
    }

    /** Changes the name, and the language only when one is given. */
    public void updateProfile(String fullName, String language) {
        this.fullName = fullName;
        if (language != null) {
            this.preferredLanguage = language;
        }
    }

    public void changeLanguage(String language) {
        this.preferredLanguage = language;
    }

    public Long getId() { return id; }
    public String getPasswordHash() { return passwordHash; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
    public Role getRole() { return role; }
    public String getPreferredLanguage() { return preferredLanguage; }
}