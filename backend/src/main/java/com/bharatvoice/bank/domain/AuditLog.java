package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity @Table(name = "audit_logs")
public class AuditLog {
    @Id public UUID id = UUID.randomUUID();
    public String actor;
    public String action;
    public String resource;
    public String outcome;            // SUCCESS | DENIED | FAILED
    @Column(length = 500) public String detail;
    public Instant createdAt = Instant.now();
}
