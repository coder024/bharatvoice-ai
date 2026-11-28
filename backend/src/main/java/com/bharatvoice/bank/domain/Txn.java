package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "transactions", uniqueConstraints = @UniqueConstraint(columnNames = {"accountId", "idempotencyKey"}))
public class Txn {
    @Id public UUID id = UUID.randomUUID();
    @Column(nullable = false) public UUID accountId;
    public String type;               // CREDIT | DEBIT
    @Column(precision = 19, scale = 2) public BigDecimal amount;
    @Column(precision = 19, scale = 2) public BigDecimal balanceAfter;
    public String description;
    public String counterparty;
    public Instant createdAt = Instant.now();
    public String idempotencyKey;     // unique per account -> duplicate transfers are impossible
}
