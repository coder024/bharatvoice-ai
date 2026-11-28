package com.bharatvoice.bank.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.UUID;

@Entity @Table(name = "loans")
public class Loan {
    @Id public UUID id = UUID.randomUUID();
    @Column(nullable = false) public UUID customerId;
    public String loanType;
    public BigDecimal principal;
    public BigDecimal annualRatePct;
    public int tenureMonths;
    public BigDecimal emiAmount;
    public BigDecimal outstanding;
    public LocalDate nextDueDate;
}
