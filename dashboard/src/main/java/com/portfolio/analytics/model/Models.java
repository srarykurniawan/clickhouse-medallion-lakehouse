package com.portfolio.analytics.model;

/** DTO read-only untuk response API (Java record = immutable + auto-serialized oleh Jackson). */
public final class Models {
    private Models() {}

    public record KpiSummary(
            double totalRevenue, double totalProfit, double marginPct, long totalOrders, long totalCustomers,
            double avgOrderValue, String latestMonth, double latestMonthRevenue, Double momGrowthPct) {}

    public record MonthlyKpi(
            String month, double netRevenue, double grossProfit, long orders, long activeCustomers,
            double grossMarginPct, double avgOrderValue, double cancelRatePct, Double momGrowthPct) {}

    public record CategoryPerformance(
            String category, long unitsSold, double netRevenue, double grossProfit, double marginPct) {}

    public record ProductPerformance(
            long rank, String productName, String category, String brand,
            long unitsSold, double netRevenue, double grossProfit, double marginPct) {}

    public record SegmentSummary(String segment, long customers, double monetary) {}

    public record ProvinceSales(String province, long customers, long orders, double netRevenue) {}

    public record PipelineStatus(String status, String lastStage, String goldUpdatedAt, String message) {}

    public record RecentCdcEvent(
            String receivedAt, String tableName, String operation, String recordKey, String detail) {}
}
