package com.bharatvoice.bank.web;

import com.bharatvoice.bank.audit.AuditService;
import com.bharatvoice.bank.repo.*;
import com.bharatvoice.bank.security.JwtService;
import com.bharatvoice.bank.web.Dtos.*;
import jakarta.validation.Valid;
import java.time.Instant;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final CustomerRepository customers;
    private final AccountRepository accounts;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final AuditService audit;

    public AuthController(CustomerRepository customers, AccountRepository accounts, PasswordEncoder encoder, JwtService jwt, AuditService audit) {
        this.customers = customers; this.accounts = accounts; this.encoder = encoder; this.jwt = jwt; this.audit = audit;
    }

    @PostMapping("/pin")
    public LoginResponse login(@Valid @RequestBody PinLogin in) {
        var c = customers.findByPhone(in.phone()).orElseThrow(() -> new ApiException(401, "INVALID_CREDENTIALS", "Invalid phone or PIN"));
        if (c.lockedUntil != null && c.lockedUntil.isAfter(Instant.now())) {
            audit.log(c.id.toString(), "LOGIN", "customer", "DENIED", "account locked");
            throw new ApiException(423, "ACCOUNT_LOCKED", "Too many attempts; try later or contact an agent");
        }
        if (!encoder.matches(in.pin(), c.pinHash)) {
            c.failedAttempts++;
            if (c.failedAttempts >= 3) { c.lockedUntil = Instant.now().plusSeconds(900); c.failedAttempts = 0; }
            customers.save(c);
            audit.log(c.id.toString(), "LOGIN", "customer", "DENIED", "bad pin");
            throw new ApiException(401, "INVALID_CREDENTIALS", "Invalid phone or PIN");
        }
        c.failedAttempts = 0; customers.save(c);
        audit.log(c.id.toString(), "LOGIN", "customer", "SUCCESS", "");
        var accts = accounts.findByCustomerId(c.id).stream().map(a -> new AccountSummary(a.accountNumber, a.balance)).toList();
        return new LoginResponse(jwt.issue(c.id), c.name, c.preferredLanguage, accts);
    }
}
