package com.bharatvoice.bank.web;

import java.time.Instant;
import java.util.Map;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.ResponseEntity;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class GlobalExceptionHandler {
    private ResponseEntity<Map<String, Object>> body(int status, String code, String msg) {
        return ResponseEntity.status(status).body(Map.of("code", code, "message", msg, "timestamp", Instant.now().toString()));
    }
    @ExceptionHandler(ApiException.class)
    ResponseEntity<Map<String, Object>> api(ApiException e) { return body(e.status, e.code, e.getMessage()); }

    @ExceptionHandler(ObjectOptimisticLockingFailureException.class)
    ResponseEntity<Map<String, Object>> lock(Exception e) { return body(409, "CONCURRENT_UPDATE", "Account was updated concurrently, retry"); }

    @ExceptionHandler(DataIntegrityViolationException.class)
    ResponseEntity<Map<String, Object>> dup(Exception e) { return body(409, "DUPLICATE_IN_FLIGHT", "Same idempotency key is being processed, retry"); }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<Map<String, Object>> invalid(MethodArgumentNotValidException e) { return body(400, "VALIDATION_ERROR", e.getBindingResult().getFieldErrors().toString()); }
}
