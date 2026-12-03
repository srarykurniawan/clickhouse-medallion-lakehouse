package com.portfolio.analytics.controller;

import java.time.LocalDate;
import java.util.List;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import com.portfolio.analytics.model.Models.CategoryPerformance;
import com.portfolio.analytics.model.Models.KpiSummary;
import com.portfolio.analytics.model.Models.MonthlyKpi;
import com.portfolio.analytics.model.Models.PipelineStatus;
import com.portfolio.analytics.model.Models.ProductPerformance;
import com.portfolio.analytics.model.Models.ProvinceSales;
import com.portfolio.analytics.model.Models.RecentCdcEvent;
import com.portfolio.analytics.model.Models.SegmentSummary;
import com.portfolio.analytics.repository.AnalyticsRepository;

@RestController
@RequestMapping("/api")
public class AnalyticsController {

    private final AnalyticsRepository repo;

    public AnalyticsController(AnalyticsRepository repo) {
        this.repo = repo;
    }

    @GetMapping("/kpi")
    public KpiSummary kpi(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.kpiSummary(from, to);
    }

    @GetMapping("/monthly")
    public List<MonthlyKpi> monthly(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.monthlyKpi(from, to);
    }

    @GetMapping("/categories")
    public List<CategoryPerformance> categories(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.categories(from, to);
    }

    @GetMapping("/top-products")
    public List<ProductPerformance> topProducts(
            @RequestParam(defaultValue = "10") int limit,
            @RequestParam(required = false) String category,
            @RequestParam(required = false) String province,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.topProducts(Math.max(1, Math.min(limit, 50)), category, province, from, to);
    }

    @GetMapping("/rfm-segments")
    public List<SegmentSummary> rfmSegments(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.rfmSegments(from, to);
    }

    @GetMapping("/provinces")
    public List<ProvinceSales> provinces(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to) {
        validateRange(from, to);
        return repo.provinces(from, to);
    }

    @GetMapping("/status")
    public PipelineStatus status() {
        return repo.pipelineStatus();
    }

    @GetMapping("/cdc/recent")
    public List<RecentCdcEvent> recentCdcEvents(@RequestParam(defaultValue = "12") int limit) {
        return repo.recentCdcEvents(Math.max(1, Math.min(limit, 100)));
    }

    private static void validateRange(LocalDate from, LocalDate to) {
        if (from != null && to != null && from.isAfter(to)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "'from' must be on or before 'to'");
        }
    }
}
