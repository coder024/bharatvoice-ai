package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity @Table(name = "customers")
public class Customer {
    @Id public UUID id = UUID.randomUUID();
    @Column(unique = true, nullable = false) public String phone;
    public String name;
    public String pinHash;
    public String preferredLanguage = "en";
    public int failedAttempts;
    public Instant lockedUntil;
}
