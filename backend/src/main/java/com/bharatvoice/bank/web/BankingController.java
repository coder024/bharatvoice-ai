package com.bharatvoice.bank.web;

import com.bharatvoice.bank.service.BankingService;
import com.bharatvoice.bank.web.Dtos.*;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1")
@SecurityRequirement(name = "bearer-jwt")
public class BankingController {
    private final BankingService svc;
    public BankingController(BankingService svc) { this.svc = svc; }

    private UUID me(Authentication a) { return UUID.fromString(a.getName()); }

    @GetMapping("/accounts")
    public List<AccountSummary> accounts(Authentication a) { return svc.listAccounts(me(a)); }

    @GetMapping("/accounts/{acct}/balance")
    public AccountSummary balance(Authentication a, @PathVariable String acct) { return svc.balance(me(a), acct); }

    @GetMapping("/accounts/{acct}/transactions")
    public List<TxnView> txns(Authentication a, @PathVariable String acct, @RequestParam(defaultValue = "5") int limit) {
        return svc.recentTransactions(me(a), acct, limit);
    }

    @PostMapping("/accounts/{acct}/transfers")
    public TransferResult transfer(Authentication a, @PathVariable String acct,
                                   @RequestHeader(value = "Idempotency-Key", required = false) String key,
                                   @Valid @RequestBody TransferRequest body) {
        return svc.transfer(me(a), acct, body, key);
    }

    @GetMapping("/loans")
    public LoanView loan(Authentication a) { return svc.loanInfo(me(a)); }

    @GetMapping("/loans/emi-schedule")
    public List<EmiRow> emi(Authentication a, @RequestParam(defaultValue = "3") int months) { return svc.emiSchedule(me(a), months); }

    @PostMapping("/service-requests")
    public ServiceRequestOut raise(Authentication a, @Valid @RequestBody ServiceRequestIn in) { return svc.raiseRequest(me(a), in); }
}
