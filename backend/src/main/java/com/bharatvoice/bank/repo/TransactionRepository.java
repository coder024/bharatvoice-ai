package com.bharatvoice.bank.repo;

import com.bharatvoice.bank.domain.*;
import java.util.*;
import org.springframework.data.jpa.repository.JpaRepository;

public interface TransactionRepository extends JpaRepository<Txn, UUID> {
    Optional<Txn> findByAccountIdAndIdempotencyKey(UUID accountId, String key);
    List<Txn> findByAccountIdOrderByCreatedAtDesc(UUID accountId, org.springframework.data.domain.Pageable page);
}
