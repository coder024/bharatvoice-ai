package com.bharatvoice.bank.web;

import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

public final class Dtos {
    private Dtos() {}
    public record PinLogin(@NotBlank String phone, @NotBlank @Pattern(regexp = "\\d{4}") String pin) {}
    public record AccountSummary(String accountNumber, BigDecimal balance) {}
    public record LoginResponse(String token, String customerName, String preferredLanguage, List<AccountSummary> accounts) {}
    public record TxnView(String type, BigDecimal amount, String description, String counterparty, Instant createdAt) {}
    public record TransferRequest(@NotBlank String toAccount, @NotNull @DecimalMin("1.00") BigDecimal amount, String remark) {}
    public record TransferResult(String transactionId, BigDecimal balanceAfter, boolean duplicate) {}
    public record LoanView(String loanType, BigDecimal principal, BigDecimal annualRatePct, int tenureMonths,
                           BigDecimal emiAmount, BigDecimal outstanding, LocalDate nextDueDate) {}
    public record EmiRow(int installment, LocalDate dueDate, BigDecimal emi, BigDecimal principalPart, BigDecimal interestPart, BigDecimal balanceAfter) {}
    public record ServiceRequestIn(@NotBlank String type, @Size(max = 1000) String details) {}
    public record ServiceRequestOut(String reference, String status) {}
}
