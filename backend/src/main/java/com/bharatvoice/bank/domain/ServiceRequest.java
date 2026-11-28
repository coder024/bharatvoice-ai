package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity @Table(name = "service_requests")
public class ServiceRequest {
    @Id public UUID id = UUID.randomUUID();
    @Column(nullable = false) public UUID customerId;
    public String type;
    @Column(length = 1000) public String details;
    public String status = "OPEN";
    public String reference;
    public Instant createdAt = Instant.now();
}
