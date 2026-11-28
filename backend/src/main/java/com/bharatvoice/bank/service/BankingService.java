package com.bharatvoice.bank.service;

import com.bharatvoice.bank.audit.AuditService;
import com.bharatvoice.bank.domain.*;
import com.bharatvoice.bank.repo.*;
import com.bharatvoice.bank.web.ApiException;
import com.bharatvoice.bank.web.Dtos.*;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BankingService {
    private final AccountRepository accounts;
    private final TransactionRepository txns;
    private final LoanRepository loans;
    private final ServiceRequestRepository requests;
    private final AuditService audit;
    private final BigDecimal transferLimit;

    public BankingService(AccountRepository accounts, TransactionRepository txns, LoanRepository loans,
                          ServiceRequestRepository requests, AuditService audit,
                          @Value("${bank.transfer-limit}") BigDecimal transferLimit) {
        this.accounts = accounts; this.txns = txns; this.loans = loans; this.requests = requests;
        this.audit = audit; this.transferLimit = transferLimit;
    }

    /** Authorization: the account must belong to the authenticated customer. Never trust client-supplied ownership. */
    Account owned(UUID customerId, String accountNumber) {
        Account a = accounts.findByAccountNumber(accountNumber)
                .orElseThrow(() -> new ApiException(404, "ACCOUNT_NOT_FOUND", "No such account"));
        if (!a.customerId.equals(customerId)) {
            audit.log(customerId.toString(), "ACCOUNT_ACCESS", "account:" + accountNumber, "DENIED", "caller is not the owner");
            throw new ApiException(403, "FORBIDDEN", "Account does not belong to the caller");
        }
        return a;
    }

    public List<AccountSummary> listAccounts(UUID customerId) {
        return accounts.findByCustomerId(customerId).stream().map(a -> new AccountSummary(a.accountNumber, a.balance)).toList();
    }

    public AccountSummary balance(UUID customerId, String accountNumber) {
        Account a = owned(customerId, accountNumber);
        audit.log(customerId.toString(), "BALANCE_CHECK", "account:" + accountNumber, "SUCCESS", "");
        return new AccountSummary(a.accountNumber, a.balance);
    }

    public List<TxnView> recentTransactions(UUID customerId, String accountNumber, int limit) {
        Account a = owned(customerId, accountNumber);
        int n = Math.max(1, Math.min(limit, 20));
        audit.log(customerId.toString(), "TXN_HISTORY", "account:" + accountNumber, "SUCCESS", "limit=" + n);
        return txns.findByAccountIdOrderByCreatedAtDesc(a.id, PageRequest.of(0, n)).stream()
                .map(t -> new TxnView(t.type, t.amount, t.description, t.counterparty, t.createdAt)).toList();
    }

    @Transactional
    public TransferResult transfer(UUID customerId, String fromAccount, TransferRequest req, String idempotencyKey) {
        if (idempotencyKey == null || idempotencyKey.isBlank())
            throw new ApiException(400, "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required");
        Account a = owned(customerId, fromAccount);

        var existing = txns.findByAccountIdAndIdempotencyKey(a.id, idempotencyKey);
        if (existing.isPresent())   // replay of an already-processed request -> same result, no second debit
            return new TransferResult(existing.get().id.toString(), existing.get().balanceAfter, true);

        if (req.amount().compareTo(transferLimit) > 0) {
            audit.log(customerId.toString(), "TRANSFER", "account:" + fromAccount, "DENIED", "step-up required, amount over limit");
            throw new ApiException(403, "STEP_UP_REQUIRED", "Amount exceeds the voice-channel limit; human verification required");
        }
        if (a.balance.compareTo(req.amount()) < 0) {
            audit.log(customerId.toString(), "TRANSFER", "account:" + fromAccount, "FAILED", "insufficient funds");
            throw new ApiException(422, "INSUFFICIENT_FUNDS", "Insufficient balance");
        }
        a.balance = a.balance.subtract(req.amount()).setScale(2, RoundingMode.HALF_UP);
        accounts.saveAndFlush(a);   // @Version check: a concurrent debit makes one of the two fail with 409

        Txn t = new Txn();
        t.accountId = a.id; t.type = "DEBIT"; t.amount = req.amount(); t.balanceAfter = a.balance;
        t.description = req.remark() == null ? "Transfer" : req.remark();
        t.counterparty = req.toAccount(); t.idempotencyKey = idempotencyKey;
        txns.saveAndFlush(t);
        audit.log(customerId.toString(), "TRANSFER", "account:" + fromAccount, "SUCCESS", "amount=" + req.amount());
        return new TransferResult(t.id.toString(), a.balance, false);
    }

    public LoanView loanInfo(UUID customerId) {
        Loan l = loans.findByCustomerId(customerId).stream().findFirst()
                .orElseThrow(() -> new ApiException(404, "NO_LOAN", "No active loan"));
        audit.log(customerId.toString(), "LOAN_INFO", "loan:" + l.id, "SUCCESS", "");
        return new LoanView(l.loanType, l.principal, l.annualRatePct, l.tenureMonths, l.emiAmount, l.outstanding, l.nextDueDate);
    }

    public List<EmiRow> emiSchedule(UUID customerId, int months) {
        Loan l = loans.findByCustomerId(customerId).stream().findFirst()
                .orElseThrow(() -> new ApiException(404, "NO_LOAN", "No active loan"));
        double r = l.annualRatePct.doubleValue() / 1200.0;
        BigDecimal bal = l.outstanding;
        List<EmiRow> rows = new ArrayList<>();
        for (int i = 1; i <= Math.min(Math.max(months, 1), 12) && bal.signum() > 0; i++) {
            BigDecimal interest = bal.multiply(BigDecimal.valueOf(r)).setScale(2, RoundingMode.HALF_UP);
            BigDecimal principalPart = l.emiAmount.subtract(interest).min(bal);
            bal = bal.subtract(principalPart);
            rows.add(new EmiRow(i, l.nextDueDate.plusMonths(i - 1L), l.emiAmount, principalPart, interest, bal));
        }
        audit.log(customerId.toString(), "EMI_SCHEDULE", "loan:" + l.id, "SUCCESS", "months=" + months);
        return rows;
    }

    public ServiceRequestOut raiseRequest(UUID customerId, ServiceRequestIn in) {
        ServiceRequest s = new ServiceRequest();
        s.customerId = customerId; s.type = in.type(); s.details = in.details();
        s.reference = "SR" + System.currentTimeMillis() % 1_000_000;
        requests.save(s);
        audit.log(customerId.toString(), "SERVICE_REQUEST", "sr:" + s.reference, "SUCCESS", in.type());
        return new ServiceRequestOut(s.reference, s.status);
    }
}
