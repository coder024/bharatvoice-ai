package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity @Table(name = "accounts")
public class Account {
    @Id public UUID id = UUID.randomUUID();
    @Column(nullable = false) public UUID customerId;
    @Column(unique = true, nullable = false) public String accountNumber;
    @Column(precision = 19, scale = 2, nullable = false) public BigDecimal balance = BigDecimal.ZERO;
    @Version public Long version;   // optimistic locking: concurrent debits cannot both succeed silently
}
