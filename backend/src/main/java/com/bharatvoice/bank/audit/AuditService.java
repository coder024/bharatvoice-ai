package com.bharatvoice.bank.audit;

import com.bharatvoice.bank.domain.AuditLog;
import com.bharatvoice.bank.repo.AuditLogRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {
    private static final Logger log = LoggerFactory.getLogger(AuditService.class);
    private final AuditLogRepository repo;
    private final KafkaTemplate<String, String> kafka;

    public AuditService(AuditLogRepository repo, KafkaTemplate<String, String> kafka) {
        this.repo = repo;
        this.kafka = kafka;
    }

    /** REQUIRES_NEW so DENIED/FAILED audit rows survive even when the caller's transaction rolls back. */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void log(String actor, String action, String resource, String outcome, String detail) {
        AuditLog a = new AuditLog();
        a.actor = actor; a.action = action; a.resource = resource; a.outcome = outcome; a.detail = detail;
        repo.save(a);
        try {  // Kafka is best-effort: the DB row is the source of truth
            kafka.send("bank.audit", actor, String.format(
                "{\"actor\":\"%s\",\"action\":\"%s\",\"resource\":\"%s\",\"outcome\":\"%s\"}", actor, action, resource, outcome));
        } catch (Exception e) {
            log.warn("Kafka audit publish failed: {}", e.getMessage());
        }
    }
}
