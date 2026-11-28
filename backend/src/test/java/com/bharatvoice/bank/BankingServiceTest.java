package com.bharatvoice.bank;

import static org.junit.jupiter.api.Assertions.*;

import com.bharatvoice.bank.domain.*;
import com.bharatvoice.bank.repo.*;
import com.bharatvoice.bank.service.BankingService;
import com.bharatvoice.bank.web.ApiException;
import com.bharatvoice.bank.web.Dtos.TransferRequest;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class BankingServiceTest {
    @Autowired BankingService svc;
    @Autowired AccountRepository accounts;

    UUID owner, intruder; String acct;

    @BeforeEach
    void setup() {
        owner = UUID.randomUUID(); intruder = UUID.randomUUID();
        Account a = new Account();
        a.customerId = owner; a.accountNumber = "T" + System.nanoTime(); a.balance = new BigDecimal("100000.00");
        accounts.save(a); acct = a.accountNumber;
    }

    @Test
    void sameIdempotencyKeyDebitsOnlyOnce() {
        var req = new TransferRequest("BV9999", new BigDecimal("100"), "test");
        var first = svc.transfer(owner, acct, req, "key-1");
        var second = svc.transfer(owner, acct, req, "key-1");
        assertFalse(first.duplicate());
        assertTrue(second.duplicate());
        assertEquals(first.transactionId(), second.transactionId());
        assertEquals(0, new BigDecimal("99900.00").compareTo(accounts.findByAccountNumber(acct).get().balance));
    }

    @Test
    void otherCustomerCannotReadOrTransfer() {
        assertEquals(403, assertThrows(ApiException.class, () -> svc.balance(intruder, acct)).status);
        var req = new TransferRequest("BV9999", new BigDecimal("10"), "x");
        assertEquals(403, assertThrows(ApiException.class, () -> svc.transfer(intruder, acct, req, "k")).status);
    }

    @Test
    void overLimitRequiresStepUp() {
        var req = new TransferRequest("BV9999", new BigDecimal("75000"), "big");
        var ex = assertThrows(ApiException.class, () -> svc.transfer(owner, acct, req, "k-big"));
        assertEquals("STEP_UP_REQUIRED", ex.code);
    }

    @Test
    void insufficientFundsIs422() {
        var small = new Account();
        small.customerId = owner; small.accountNumber = "S" + System.nanoTime(); small.balance = new BigDecimal("50.00");
        accounts.save(small);
        var req = new TransferRequest("BV9999", new BigDecimal("500"), "x");
        assertEquals(422, assertThrows(ApiException.class, () -> svc.transfer(owner, small.accountNumber, req, "c")).status);
    }
}
