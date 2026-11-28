package com.bharatvoice.bank.repo;

import com.bharatvoice.bank.domain.*;
import java.util.*;
import org.springframework.data.jpa.repository.JpaRepository;

public interface LoanRepository extends JpaRepository<Loan, UUID> {
    List<Loan> findByCustomerId(UUID customerId);
}
