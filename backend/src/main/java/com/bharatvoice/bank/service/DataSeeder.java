package com.bharatvoice.bank.service;

import com.bharatvoice.bank.domain.*;
import com.bharatvoice.bank.repo.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/** Demo data. Ravi (Hindi) PIN 1234, Lakshmi (Telugu) PIN 4321. */
@Component @Profile("!test")
public class DataSeeder implements ApplicationRunner {
    private final CustomerRepository customers; private final AccountRepository accounts;
    private final TransactionRepository txns; private final LoanRepository loans; private final PasswordEncoder enc;

    public DataSeeder(CustomerRepository c, AccountRepository a, TransactionRepository t, LoanRepository l, PasswordEncoder e) {
        customers = c; accounts = a; txns = t; loans = l; enc = e;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (customers.count() > 0) return;
        seed("9000000001", "Ravi Kumar", "1234", "hi", "BV0001", "54231.75", new String[][]{
            {"DEBIT", "1250.00", "Swiggy order", "Swiggy"}, {"CREDIT", "30000.00", "Salary", "ACME Corp"},
            {"DEBIT", "899.00", "Electricity bill", "TSSPDCL"}, {"DEBIT", "2100.00", "Groceries", "BigBasket"}}, "300000", "10.5", 36, "9750.00");
        seed("9000000002", "Lakshmi Devi", "4321", "te", "BV0002", "12000.00", new String[][]{
            {"CREDIT", "15000.00", "Transfer received", "BV0001"}, {"DEBIT", "450.00", "Metro recharge", "HMRL"}}, "500000", "9.5", 60, "10500.00");
    }

    private void seed(String phone, String name, String pin, String lang, String acctNo, String bal, String[][] ts,
                      String principal, String rate, int tenure, String emi) {
        Customer c = new Customer(); c.phone = phone; c.name = name; c.pinHash = enc.encode(pin); c.preferredLanguage = lang;
        customers.save(c);
        Account a = new Account(); a.customerId = c.id; a.accountNumber = acctNo; a.balance = new BigDecimal(bal);
        accounts.save(a);
        int i = ts.length;
        for (String[] t : ts) {
            Txn x = new Txn(); x.accountId = a.id; x.type = t[0]; x.amount = new BigDecimal(t[1]); x.description = t[2];
            x.counterparty = t[3]; x.createdAt = Instant.now().minus(i--, ChronoUnit.DAYS); x.balanceAfter = a.balance;
            txns.save(x);
        }
        Loan l = new Loan(); l.customerId = c.id; l.loanType = "Personal Loan"; l.principal = new BigDecimal(principal);
        l.annualRatePct = new BigDecimal(rate); l.tenureMonths = tenure; l.emiAmount = new BigDecimal(emi);
        l.outstanding = new BigDecimal(principal).multiply(new BigDecimal("0.8")); l.nextDueDate = LocalDate.now().plusDays(9);
        loans.save(l);
    }
}
