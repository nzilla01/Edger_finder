namespace fontend.Services;

public static class ReleaseSignalCalculator
{
    private static readonly string[] LowerIsBetterTerms =
    [
        "unemployment", "jobless claims", "initial claims", "continuing claims",
        "claimant count"
    ];

    private static readonly string[] HigherIsBetterTerms =
    [
        "inflation", "CPI", "PCE", "PPI", "HICP", "consumer price",
        "producer price", "price index",
        "federal funds", "fed funds", "deposit facility", "refinancing", "marginal lending",
        "bank rate", "policy rate", "overnight rate", "cash rate", "official cash rate",
        "interest rate",
        "GDP", "gross domestic product", "retail sales", "durable goods",
        "industrial production", "factory orders", "business barometer", "PMI",
        "nonfarm payrolls", "payroll", "employment change", "job creation",
        "new home sales", "housing starts", "trade balance", "exports",
        "earnings", "wage", "building permits", "confidence", "sentiment",
        "house price", "home price", "Tankan", "Shunto", "personal spending",
        "household consumption", "capacity utilization", "capacity utilisation",
        "services activity", "business outlook", "business confidence",
        "exchange rate", "domestic credit"
    ];

    public static IEnumerable<EconomicEvent> LatestActuals(
        IEnumerable<EconomicEvent> releases,
        DateTimeOffset? start = null,
        DateTimeOffset? end = null)
    {
        var candidates = releases
            .Where(item => item.ActualValue is not null)
            .Where(item => IsWithin(item.Period, start, end));

        return candidates
            .GroupBy(item => $"{item.Currency.ToUpperInvariant()}\0{item.Name.ToUpperInvariant()}")
            .Select(group => group
                .OrderByDescending(item => ParseDate(item.Period) ?? DateTimeOffset.MinValue)
                .First())
            .OrderByDescending(item => ParseDate(item.Period) ?? DateTimeOffset.MinValue);
    }

    public static string GetSignal(EconomicEvent item)
    {
        if (item.ActualValue is null || item.ForecastValue is null)
        {
            return "unavailable";
        }

        var category = GetSignalCategory(item);
        if (category is null || category is "Policy" or "Inflation")
        {
            return "unscored";
        }

        var higherIsBetter = IsHigherBetter(item.Name);
        if (higherIsBetter is null)
        {
            return "unscored";
        }

        var comparison = item.ActualValue.Value.CompareTo(item.ForecastValue.Value);
        if (comparison == 0)
        {
            return "neutral";
        }

        return (higherIsBetter.Value ? comparison > 0 : comparison < 0)
            ? "better"
            : "worse";
    }

    public static string DescribeSignal(string signal, EconomicEvent item) => signal switch
    {
        "better" => "Above forecast; currency impact depends on policy context",
        "worse" => "Below forecast; currency impact depends on policy context",
        "neutral" => "In line with forecast",
        "unscored" => "Direction unknown",
        "unavailable" => "Actual or forecast unavailable",
        _ => "Signal unavailable"
    };

    public static double? GetReleaseScore(
        EconomicEvent item,
        IReadOnlyCollection<EconomicEvent> allEvents)
    {
        if (GetSignalCategory(item) is "Policy" or "Inflation")
        {
            return null;
        }

        var signal = GetSignal(item);
        if (signal == "neutral")
        {
            return 0;
        }
        if (signal is not ("better" or "worse"))
        {
            return null;
        }

        var surprise = Math.Abs(item.ActualValue!.Value - item.ForecastValue!.Value);
        var releaseDate = ParseDate(item.Period);
        var previousSurprises = releaseDate is null
            ? Array.Empty<double>()
            : allEvents
                .Where(candidate =>
                    string.Equals(candidate.Currency, item.Currency, StringComparison.OrdinalIgnoreCase) &&
                    string.Equals(candidate.Name, item.Name, StringComparison.OrdinalIgnoreCase))
                .Where(candidate => candidate.ActualValue.HasValue && candidate.ForecastValue.HasValue)
                .Select(candidate => (Event: candidate, Date: ParseDate(candidate.Period)))
                .Where(candidate => candidate.Date is not null && candidate.Date.Value < releaseDate.Value)
                .OrderByDescending(candidate => candidate.Date)
                .Take(12)
                .Select(candidate => Math.Abs(
                    candidate.Event.ActualValue.GetValueOrDefault() -
                    candidate.Event.ForecastValue.GetValueOrDefault()))
                .ToArray();

        var usual = previousSurprises.Length < 3 ? 0 : previousSurprises.Average();
        var size = previousSurprises.Length < 3 || usual == 0
            ? 5
            : Math.Min(10, 5 * surprise / usual);

        return signal == "better" ? size : -size;
    }

    public static string? GetSignalCategory(EconomicEvent item)
    {
        if (!item.IsApproved)
        {
            return null;
        }

        return item.Category.Trim().ToLowerInvariant() switch
        {
            "policy" or "monetary policy" => "Policy",
            "inflation" => "Inflation",
            "employment" => "Employment",
            "growth" => "Growth",
            _ => null
        };
    }

    public static double? GetAverageReleaseScore(
        IEnumerable<EconomicEvent> releases,
        IReadOnlyCollection<EconomicEvent> allEvents)
    {
        var scores = releases
            .Select(item => GetReleaseScore(item, allEvents))
            .Where(score => score.HasValue)
            .Select(score => score.GetValueOrDefault())
            .ToArray();

        return scores.Length == 0 ? null : scores.Average();
    }

    public static string GetDisplayCategory(EconomicEvent item)
    {
        var name = item.Name;
        if (ContainsAny(name, "house price", "home price"))
        {
            return "Growth";
        }
        if (ContainsAny(name, "hourly earnings", "average earnings", "wage", "claimant count"))
        {
            return "Employment";
        }

        var category = item.Category.Trim();
        if (category.Equals("Inflation", StringComparison.OrdinalIgnoreCase)) return "Inflation";
        if (category.Equals("Employment", StringComparison.OrdinalIgnoreCase)) return "Employment";
        if (category.Equals("Growth", StringComparison.OrdinalIgnoreCase)) return "Growth";
        if (category.Equals("Policy", StringComparison.OrdinalIgnoreCase) ||
            category.Equals("Monetary Policy", StringComparison.OrdinalIgnoreCase)) return "Policy";
        if (category.Equals("External", StringComparison.OrdinalIgnoreCase)) return "External";
        if (category.Equals("Trade", StringComparison.OrdinalIgnoreCase)) return "External";

        if (category.Equals("Housing", StringComparison.OrdinalIgnoreCase) ||
            category.Equals("Sentiment", StringComparison.OrdinalIgnoreCase))
        {
            return "Growth";
        }

        if (ContainsAny(name, "GDP", "gross domestic product", "retail sales", "durable goods",
                "industrial production", "factory orders", "business barometer", "PMI",
                "housing", "home sales", "building permits", "construction starts"))
        {
            return "Growth";
        }
        if (ContainsAny(name, "trade balance", "trade deficit", "trade surplus", "exports", "imports", "current account"))
        {
            return "Trade";
        }
        if (ContainsAny(name, "inflation", "CPI", "PCE", "PPI", "HICP", "consumer price", "producer price", "price index"))
        {
            return "Inflation";
        }
        if (ContainsAny(name, "employment", "unemployment", "payroll", "nonfarm", "jobless", "initial claims",
                "continuing claims", "earnings", "wage", "claimant count"))
        {
            return "Employment";
        }

        return "Other";
    }

    private static bool IsWithin(string? value, DateTimeOffset? start, DateTimeOffset? end)
    {
        if (start is null && end is null)
        {
            return true;
        }

        var date = ParseDate(value);
        return date is not null &&
            (start is null || date.Value >= start.Value) &&
            (end is null || date.Value <= end.Value);
    }

    private static DateTimeOffset? ParseDate(string? value) =>
        DateTimeOffset.TryParse(
            value,
            System.Globalization.CultureInfo.InvariantCulture,
            System.Globalization.DateTimeStyles.AssumeUniversal,
            out var date)
            ? date
            : null;

    private static bool? IsHigherBetter(string name)
    {
        if (ContainsAny(name, LowerIsBetterTerms))
        {
            return false;
        }
        if (ContainsAny(name, HigherIsBetterTerms))
        {
            return true;
        }

        return null;
    }

    private static bool ContainsAny(string value, IEnumerable<string> terms) =>
        terms.Any(term => value.Contains(term, StringComparison.OrdinalIgnoreCase));

    private static bool ContainsAny(string value, params string[] terms) =>
        terms.Any(term => value.Contains(term, StringComparison.OrdinalIgnoreCase));

}
