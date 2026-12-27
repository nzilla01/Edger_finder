namespace fontend.Services;

public enum MacroCategory
{
    Inflation,
    Employment,
    Growth,
    InterestRate
}

public sealed record MacroCurrencyDefinition(string Code, string Bank);

public sealed record MacroIndicatorDefinition(
    string Currency,
    string Name,
    MacroCategory Category,
    bool ReverseDirection,
    IReadOnlyList<string> SourceNames);

public sealed record MacroIndicatorScore(
    string Name,
    MacroCategory Category,
    double? Score,
    int ReleasesUsed,
    DateOnly? LatestDate);

public sealed record MacroCategoryScore(
    MacroCategory Category,
    double? Score,
    int WeightPercent,
    int IndicatorsUsed,
    int IndicatorCount,
    DateOnly? LatestDate);

public sealed record MacroCurrencyScore(
    MacroCurrencyDefinition Currency,
    MacroCategory? Priority,
    IReadOnlyDictionary<MacroCategory, MacroCategoryScore> Categories,
    IReadOnlyList<MacroIndicatorScore> Indicators,
    double? TotalScore,
    DateOnly? LatestDataDate)
{
    public bool IsComplete => TotalScore.HasValue;
}

public sealed record MacroPairScore(
    string BaseCurrency,
    string QuoteCurrency,
    double? Score,
    string? Bias);

public sealed record MacroSignalAnalysis(
    DateOnly AsOf,
    IReadOnlyList<MacroCurrencyScore> Currencies,
    IReadOnlyList<MacroPairScore> Pairs);

public static class MacroSignalCalculator
{
    public static IReadOnlyList<MacroCategory> CategoryOrder { get; } =
        Array.AsReadOnly<MacroCategory>(
        [
            MacroCategory.Inflation,
            MacroCategory.Employment,
            MacroCategory.Growth,
            MacroCategory.InterestRate
        ]);

    public static IReadOnlyList<MacroCurrencyDefinition> Currencies { get; } =
        Array.AsReadOnly<MacroCurrencyDefinition>(
        [
            new("USD", "Fed"),
            new("EUR", "ECB"),
            new("GBP", "BoE"),
            new("JPY", "BoJ"),
            new("CHF", "SNB"),
            new("CAD", "BoC"),
            new("AUD", "RBA"),
            new("NZD", "RBNZ"),
            new("CNY", "PBoC")
        ]);

    public static IReadOnlyList<MacroIndicatorDefinition> Indicators { get; } =
        Array.AsReadOnly<MacroIndicatorDefinition>(
        [
            Metric("USD", "Core PCE", MacroCategory.Inflation, false,
                "Core PCE Price Index y/y"),
            Metric("USD", "Headline PCE", MacroCategory.Inflation, false,
                "PCE Price Index y/y"),
            Metric("USD", "CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("USD", "Nonfarm payrolls", MacroCategory.Employment, false,
                "Nonfarm Payrolls"),
            Metric("USD", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("USD", "Average hourly earnings", MacroCategory.Employment, false,
                "Average Hourly Earnings y/y"),
            Metric("USD", "GDP", MacroCategory.Growth, false,
                "GDP q/q"),
            Metric("USD", "ISM Manufacturing PMI", MacroCategory.Growth, false,
                "ISM Manufacturing PMI"),
            Metric("USD", "ISM Services PMI", MacroCategory.Growth, false,
                "ISM Non-Manufacturing PMI"),
            Metric("USD", "Fed policy rate", MacroCategory.InterestRate, false,
                "Fed Interest Rate Decision"),

            Metric("EUR", "Headline HICP", MacroCategory.Inflation, false,
                "HICP y/y", "Harmonised Inflation Rate YoY Final", "Harmonised Inflation Rate YoY"),
            Metric("EUR", "Core HICP", MacroCategory.Inflation, false,
                "CPI excl. Energy and Unprocessed Food y/y", "Core CPI y/y"),
            Metric("EUR", "Services inflation", MacroCategory.Inflation, false,
                "Services Inflation YoY", "Services Inflation y/y"),
            Metric("EUR", "Negotiated wages", MacroCategory.Employment, false,
                "Negotiated Wages y/y", "ECB Negotiated Wage Growth y/y"),
            Metric("EUR", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("EUR", "GDP", MacroCategory.Growth, false,
                "GDP q/q", "GDP Growth Rate QoQ Final", "GDP Growth Rate QoQ"),
            Metric("EUR", "Manufacturing PMI", MacroCategory.Growth, false,
                "S&P Global Manufacturing PMI"),
            Metric("EUR", "Services PMI", MacroCategory.Growth, false,
                "S&P Global Services PMI"),
            Metric("EUR", "ECB policy rate", MacroCategory.InterestRate, false,
                "ECB Interest Rate Decision"),

            Metric("GBP", "CPI", MacroCategory.Inflation, false,
                "Inflation Rate YoY", "CPI y/y"),
            Metric("GBP", "Services inflation", MacroCategory.Inflation, false,
                "Services Inflation YoY"),
            Metric("GBP", "Average earnings including bonus", MacroCategory.Employment, false,
                "Average Earnings incl. Bonus (3Mo/Yr)"),
            Metric("GBP", "Average earnings excluding bonus", MacroCategory.Employment, false,
                "Average Earnings excl. Bonus (3Mo/Yr)"),
            Metric("GBP", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("GBP", "GDP", MacroCategory.Growth, false,
                "GDP MoM"),
            Metric("GBP", "Manufacturing PMI", MacroCategory.Growth, false,
                "S&P Global Manufacturing PMI Final"),
            Metric("GBP", "Services PMI", MacroCategory.Growth, false,
                "S&P Global Services PMI Final"),
            Metric("GBP", "BoE policy rate", MacroCategory.InterestRate, false,
                "BoE Interest Rate Decision"),

            Metric("JPY", "CPI excluding fresh food", MacroCategory.Inflation, false,
                "CPI ex Fresh Food y/y", "CPI excl. Fresh Food y/y"),
            Metric("JPY", "Wages / Shunto", MacroCategory.Employment, false,
                "Labor Cash Earnings y/y", "Labour Cash Earnings y/y", "Shunto Wage Growth"),
            Metric("JPY", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("JPY", "GDP", MacroCategory.Growth, false,
                "GDP q/q", "GDP Growth Rate QoQ"),
            Metric("JPY", "Tankan manufacturing", MacroCategory.Growth, false,
                "BoJ Tankan Large Manufacturing Index"),
            Metric("JPY", "Tankan non-manufacturing", MacroCategory.Growth, false,
                "BoJ Tankan Large Non-Manufacturing Index"),
            Metric("JPY", "BoJ policy rate", MacroCategory.InterestRate, false,
                "BoJ Interest Rate Decision"),

            Metric("CHF", "CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("CHF", "Core inflation", MacroCategory.Inflation, false,
                "Core CPI y/y", "Core Inflation Rate YoY"),
            Metric("CHF", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("CHF", "GDP", MacroCategory.Growth, false,
                "GDP q/q", "GDP Growth Rate QoQ"),
            Metric("CHF", "KOF barometer", MacroCategory.Growth, false,
                "KOF Economic Barometer"),
            Metric("CHF", "SNB policy rate", MacroCategory.InterestRate, false,
                "SNB Interest Rate Decision"),

            Metric("CAD", "Headline CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("CAD", "CPI-trim", MacroCategory.Inflation, false,
                "Trimmed CPI y/y", "Trimmed CPI"),
            Metric("CAD", "CPI-median", MacroCategory.Inflation, false,
                "Median CPI y/y", "Median CPI"),
            Metric("CAD", "Employment change", MacroCategory.Employment, false,
                "Employment Change"),
            Metric("CAD", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("CAD", "Wages", MacroCategory.Employment, false,
                "Average Hourly Earnings y/y", "Average Hourly Earnings"),
            Metric("CAD", "GDP", MacroCategory.Growth, false,
                "GDP m/m"),
            Metric("CAD", "Business Outlook Survey", MacroCategory.Growth, false,
                "BoC Business Outlook Survey", "Bank of Canada Business Outlook Survey"),
            Metric("CAD", "BoC policy rate", MacroCategory.InterestRate, false,
                "BoC Interest Rate Decision"),

            Metric("AUD", "Trimmed mean CPI", MacroCategory.Inflation, false,
                "RBA Trimmed Mean CPI y/y"),
            Metric("AUD", "Headline CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("AUD", "Employment change", MacroCategory.Employment, false,
                "Employment Change"),
            Metric("AUD", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("AUD", "Wage Price Index", MacroCategory.Employment, false,
                "Wage Price Index y/y"),
            Metric("AUD", "GDP", MacroCategory.Growth, false,
                "GDP q/q"),
            Metric("AUD", "Retail / household spending", MacroCategory.Growth, false,
                "Retail Sales m/m", "Household Spending m/m", "Household Consumption q/q"),
            Metric("AUD", "RBA policy rate", MacroCategory.InterestRate, false,
                "RBA Interest Rate Decision"),

            Metric("NZD", "CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("NZD", "Non-tradables inflation", MacroCategory.Inflation, false,
                "Non-Tradables CPI y/y", "Non-tradables inflation y/y"),
            Metric("NZD", "Unemployment", MacroCategory.Employment, true,
                "Unemployment Rate"),
            Metric("NZD", "Labour cost index", MacroCategory.Employment, false,
                "Labor Cost Index y/y", "Labour Cost Index y/y"),
            Metric("NZD", "GDP", MacroCategory.Growth, false,
                "GDP q/q"),
            Metric("NZD", "Inflation expectations", MacroCategory.Growth, false,
                "RBNZ Inflation Expectations 2Y", "Inflation Expectations"),
            Metric("NZD", "RBNZ policy rate", MacroCategory.InterestRate, false,
                "RBNZ Interest Rate Decision"),

            Metric("CNY", "CPI", MacroCategory.Inflation, false,
                "CPI y/y"),
            Metric("CNY", "PPI", MacroCategory.Inflation, false,
                "PPI y/y", "Producer Price Index y/y"),
            Metric("CNY", "GDP", MacroCategory.Growth, false,
                "GDP y/y", "GDP q/q"),
            Metric("CNY", "Manufacturing PMI", MacroCategory.Growth, false,
                "Caixin Manufacturing PMI", "NBS Manufacturing PMI"),
            Metric("CNY", "Services PMI", MacroCategory.Growth, false,
                "Caixin Services PMI", "NBS Non-Manufacturing PMI"),
            Metric("CNY", "Industrial production", MacroCategory.Growth, false,
                "Industrial Production y/y"),
            Metric("CNY", "Retail sales", MacroCategory.Growth, false,
                "Retail Sales y/y"),
            Metric("CNY", "Credit growth", MacroCategory.Growth, false,
                "New Yuan Loans y/y", "Total Social Financing y/y"),
            Metric("CNY", "PBoC policy rate", MacroCategory.InterestRate, false,
                "PBoC Interest Rate Decision", "China Loan Prime Rate")
        ]);

    public static IReadOnlyDictionary<MacroCategory, int> GetWeights(
        MacroCategory? priority)
    {
        return CategoryOrder.ToDictionary(
            category => category,
            category => priority is null
                ? 25
                : category == priority.Value ? 40 : 20);
    }

    public static double? ScoreTrend(
        IReadOnlyList<double> chronologicalValues,
        bool reverseDirection = false)
    {
        if (chronologicalValues.Count < 3)
        {
            return null;
        }

        var first = chronologicalValues[^3];
        var second = chronologicalValues[^2];
        var third = chronologicalValues[^1];
        var score = first < second && second < third
            ? 10
            : first > second && second > third
                ? -10
                : 0;

        return reverseDirection ? -score : score;
    }

    public static MacroSignalAnalysis Calculate(
        IEnumerable<EconomicEvent> events,
        DateOnly asOf,
        IReadOnlyDictionary<string, MacroCategory?>? priorities = null)
    {
        var actuals = events
            .Where(item => item.ActualValue.HasValue)
            .Select(item => (Event: item, Date: ParseDate(item.Period)))
            .Where(row => row.Date.HasValue && row.Date.Value <= asOf)
            .ToArray();
        var currencyScores = Currencies
            .Select(currency => CalculateCurrency(currency, actuals, priorities, asOf))
            .ToArray();
        var scoresByCurrency = currencyScores.ToDictionary(
            score => score.Currency.Code,
            StringComparer.OrdinalIgnoreCase);
        var pairs = new List<MacroPairScore>(
            Currencies.Count * (Currencies.Count - 1) / 2);

        for (var baseIndex = 0; baseIndex < Currencies.Count - 1; baseIndex++)
        {
            for (var quoteIndex = baseIndex + 1; quoteIndex < Currencies.Count; quoteIndex++)
            {
                var baseCurrency = Currencies[baseIndex].Code;
                var quoteCurrency = Currencies[quoteIndex].Code;
                var baseScore = scoresByCurrency[baseCurrency].TotalScore;
                var quoteScore = scoresByCurrency[quoteCurrency].TotalScore;
                var pairScore = baseScore.HasValue && quoteScore.HasValue
                    ? (baseScore.Value - quoteScore.Value) / 2
                    : (double?)null;

                pairs.Add(new MacroPairScore(
                    baseCurrency,
                    quoteCurrency,
                    pairScore,
                    GetBias(pairScore)));
            }
        }

        var sortedPairs = pairs
            .OrderBy(pair => pair.Score.HasValue ? 0 : 1)
            .ThenByDescending(pair => Math.Abs(pair.Score ?? 0))
            .ToArray();

        return new MacroSignalAnalysis(asOf, currencyScores, sortedPairs);
    }

    public static string? GetBias(double? score)
    {
        if (!score.HasValue)
        {
            return null;
        }

        return score.Value switch
        {
            >= 6 => "Strong bullish",
            >= 3 => "Bullish",
            <= -6 => "Strong bearish",
            <= -3 => "Bearish",
            _ => "Neutral"
        };
    }

    public static string GetCategoryLabel(MacroCategory category) => category switch
    {
        MacroCategory.InterestRate => "Interest Rate",
        _ => category.ToString()
    };

    private static MacroCurrencyScore CalculateCurrency(
        MacroCurrencyDefinition currency,
        IReadOnlyCollection<(EconomicEvent Event, DateOnly? Date)> actuals,
        IReadOnlyDictionary<string, MacroCategory?>? priorities,
        DateOnly asOf)
    {
        var priority = priorities is not null &&
            priorities.TryGetValue(currency.Code, out var selectedPriority)
                ? selectedPriority
                : null;
        var weights = GetWeights(priority);
        var currencyIndicators = Indicators
            .Where(indicator => indicator.Currency == currency.Code)
            .Select(indicator => ScoreIndicator(indicator, actuals, asOf))
            .ToArray();
        var categoryScores = CategoryOrder.ToDictionary(
            category => category,
            category =>
            {
                var indicatorScores = currencyIndicators
                    .Where(indicator => indicator.Category == category && indicator.Score.HasValue)
                    .ToArray();
                var latestDate = indicatorScores
                    .Where(indicator => indicator.LatestDate.HasValue)
                    .Select(indicator => indicator.LatestDate!.Value)
                    .DefaultIfEmpty()
                    .Max();
                return new MacroCategoryScore(
                    category,
                    indicatorScores.Length == 0
                        ? null
                        : indicatorScores.Average(indicator => indicator.Score!.Value),
                    weights[category],
                    indicatorScores.Length,
                    currencyIndicators.Count(indicator => indicator.Category == category),
                    latestDate == default ? null : latestDate);
            });
        var isComplete = categoryScores.Values.All(category => category.Score.HasValue);
        var totalScore = isComplete
            ? categoryScores.Values.Sum(category =>
                category.Score!.Value * category.WeightPercent / 100.0)
            : (double?)null;
        var latestDataDate = currencyIndicators
            .Where(indicator => indicator.LatestDate.HasValue)
            .Select(indicator => indicator.LatestDate!.Value)
            .DefaultIfEmpty()
            .Max();

        return new MacroCurrencyScore(
            currency,
            priority,
            categoryScores,
            currencyIndicators,
            totalScore,
            latestDataDate == default ? null : latestDataDate);
    }

    private static MacroIndicatorScore ScoreIndicator(
        MacroIndicatorDefinition definition,
        IReadOnlyCollection<(EconomicEvent Event, DateOnly? Date)> actuals,
        DateOnly asOf)
    {
        var sourceNameRanks = definition.SourceNames
            .Select((name, index) => (Name: name, Index: index))
            .ToDictionary(item => item.Name, item => item.Index, StringComparer.OrdinalIgnoreCase);
        var releasesByDate = actuals
            .Where(row => string.Equals(
                row.Event.Currency,
                definition.Currency,
                StringComparison.OrdinalIgnoreCase))
            .Where(row => sourceNameRanks.ContainsKey(row.Event.Name.Trim()))
            .GroupBy(row => row.Date!.Value)
            .Select(group => group
                .OrderBy(row => sourceNameRanks[row.Event.Name.Trim()])
                .ThenByDescending(row => row.Event.Id)
                .First())
            .OrderByDescending(row => row.Date)
            .Take(3)
            .OrderBy(row => row.Date)
            .ToArray();
        var values = releasesByDate
            .Select(row => row.Event.ActualValue!.Value)
            .ToArray();
        var score = ScoreTrend(values, definition.ReverseDirection);
        var latestDate = releasesByDate.Length == 0
            ? (DateOnly?)null
            : releasesByDate[^1].Date;

        return new MacroIndicatorScore(
            definition.Name,
            definition.Category,
            score,
            releasesByDate.Length,
            latestDate);
    }

    private static MacroIndicatorDefinition Metric(
        string currency,
        string name,
        MacroCategory category,
        bool reverseDirection,
        params string[] sourceNames) =>
        new(currency, name, category, reverseDirection, sourceNames);

    private static DateOnly? ParseDate(string? value) =>
        DateTimeOffset.TryParse(
            value,
            System.Globalization.CultureInfo.InvariantCulture,
            System.Globalization.DateTimeStyles.AssumeUniversal,
            out var date)
            ? DateOnly.FromDateTime(date.UtcDateTime)
            : null;
}
