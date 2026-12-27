using System.Globalization;

namespace fontend.Services;

public static class WeeklySignalCalculator
{
    public static IReadOnlyList<string> CurrencyOrder { get; } =
        Array.AsReadOnly(new[] { "EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY" });

    public static IReadOnlyList<string> CategoryOrder { get; } =
        Array.AsReadOnly(new[] { "Policy", "Inflation", "Employment", "Growth" });

    public static GoldSignalWeights InitialGoldWeights { get; } = new();

    private static readonly (string Category, double Weight)[] CategoryWeights =
    [
        ("Policy", 25),
        ("Inflation", 15),
        ("Employment", 15),
        ("Growth", 15)
    ];

    private static readonly string[] HighImportanceTerms =
    [
        "CPI", "core inflation", "payroll", "employment change",
        "unemployment rate", "GDP", "retail sales", "PMI"
    ];

    public static WeeklyAnalysis Calculate(
        IEnumerable<EconomicEvent> events,
        IEnumerable<CentralBankArticle> news,
        DateTimeOffset cutoff,
        IReadOnlyList<string>? currencies = null,
        IEnumerable<TreasuryYieldObservation>? treasuryYields = null,
        GoldSignalWeights? goldWeights = null)
    {
        var currencyOrder = currencies ?? CurrencyOrder;
        var cutoffUtc = cutoff.ToUniversalTime();
        var eventRows = events
            .Select(item => (Event: item, Date: ParseDate(item.Period)))
            .Where(item => item.Date is not null && item.Date.Value < cutoffUtc)
            .ToArray();
        var windowStart = cutoffUtc.AddDays(-35);
        var legacyGoldWindowEvents = eventRows
            .Where(item => item.Date!.Value >= cutoffUtc.AddDays(-90))
            .ToArray();
        var eventsBeforeCutoff = eventRows
            .Select(row => row.Event)
            .ToArray();
        var newsRows = news.ToArray();
        var yieldRows = (treasuryYields ?? []).ToArray();
        var legacyGoldCurrencyScores = currencyOrder
            .Select(currency => CalculateCurrencyScore(
                currency,
                legacyGoldWindowEvents,
                eventsBeforeCutoff,
                newsRows,
                cutoffUtc))
            .ToList();
        var legacyGoldUsdStrength = CalculateLegacyGoldStrengths(
                legacyGoldCurrencyScores,
                currencyOrder)
            .FirstOrDefault(score => score.Currency == "USD")
            ?.Strength;
        var availableCurrencies = currencyOrder
            .Select(currency => CalculateWeeklyCurrencyScore(
                currency,
                eventsBeforeCutoff,
                newsRows,
                cutoffUtc))
            .ToList();
        var rankedCurrencies = CalculateStrengths(availableCurrencies, currencyOrder);
        var pairs = CalculatePairs(rankedCurrencies, currencyOrder);
        var goldSignal = CalculateGoldSignal(
            yieldRows,
            legacyGoldUsdStrength,
            cutoffUtc,
            goldWeights);

        return new WeeklyAnalysis(
            cutoffUtc,
            windowStart,
            rankedCurrencies,
            pairs,
            SelectSetups(pairs, rankedCurrencies, currencyOrder),
            goldSignal);
    }

    public static GoldSignal CalculateGoldSignal(
        IEnumerable<TreasuryYieldObservation> treasuryYields,
        double? usdStrength,
        DateTimeOffset cutoff,
        GoldSignalWeights? weights = null)
    {
        var selectedWeights = weights ?? InitialGoldWeights;
        var totalWeight = selectedWeights.TwoYear +
            selectedWeights.TenYear +
            selectedWeights.UsdStrength;
        if (!double.IsFinite(totalWeight) ||
            totalWeight <= 0 ||
            selectedWeights.TwoYear < 0 ||
            selectedWeights.TenYear < 0 ||
            selectedWeights.UsdStrength < 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(weights),
                "Gold weights must be finite, non-negative, and have a positive sum.");
        }

        var rows = treasuryYields.ToArray();
        var twoYear = CalculateYieldComponent(rows, "DGS2", cutoff, calculateScore: true);
        var tenYear = CalculateYieldComponent(rows, "DGS10", cutoff, calculateScore: true);
        var realYield = CalculateYieldComponent(rows, "DFII10", cutoff, calculateScore: false);
        var validUsdStrength = usdStrength is double value && double.IsFinite(value)
            ? value
            : (double?)null;

        var missingInputs = new List<string>();
        if (twoYear?.Score is null)
        {
            missingInputs.Add("DGS2");
        }
        if (tenYear?.Score is null)
        {
            missingInputs.Add("DGS10");
        }
        if (validUsdStrength is null)
        {
            missingInputs.Add("USD strength");
        }

        if (missingInputs.Count > 0)
        {
            return new GoldSignal(
                null,
                "No data",
                false,
                null,
                twoYear,
                tenYear,
                realYield,
                "No data",
                cutoff,
                $"No data: {string.Join(", ", missingInputs)} is missing, stale, or lacks enough pre-cutoff history.");
        }

        var usdContribution = -validUsdStrength!.Value *
            selectedWeights.UsdStrength / totalWeight;
        var score = (
            twoYear!.Score!.Value * selectedWeights.TwoYear +
            tenYear!.Score!.Value * selectedWeights.TenYear +
            -validUsdStrength.Value * selectedWeights.UsdStrength) / totalWeight;
        var bias = GetBias(score);
        var realChange = realYield is { IsFresh: true, FiveDayChange: double change }
            ? change
            : (double?)null;
        var realYieldCheck = realChange is not double freshRealChange
            ? "No data"
            : GetRealYieldCheck(score, freshRealChange);
        var watchOnly = realYieldCheck == "Conflicts (Watch only)";
        var realYieldExplanation = realChange is double knownRealChange
            ? $"{GetYieldDirection(knownRealChange)} ({realYieldCheck.ToLowerInvariant()})"
            : "data unavailable";
        var explanation =
            $"2Y score {FormatExplanationNumber(twoYear.Score.Value)}; " +
            $"10Y score {FormatExplanationNumber(tenYear.Score.Value)}; " +
            $"USD contribution {FormatExplanationNumber(usdContribution)} " +
            $"from USD strength {FormatExplanationNumber(validUsdStrength.Value)}; " +
            $"DFII10 {realYieldExplanation}. " +
            "The USD-gold inverse relationship is a tendency, not a guarantee.";

        return new GoldSignal(
            score,
            bias,
            watchOnly,
            usdContribution,
            twoYear,
            tenYear,
            realYield,
            realYieldCheck,
            cutoff,
            explanation);
    }

    public static double GetRecencyWeight(DateTimeOffset releaseDate, DateTimeOffset cutoff) =>
        Math.Pow(
            0.5,
            (cutoff.ToUniversalTime() - releaseDate.ToUniversalTime()).TotalDays / 21.0);

    public static int GetImportance(string eventName) =>
        ContainsAny(eventName, HighImportanceTerms) ? 3 : 1;

    public static IReadOnlyList<CurrencyScore> CalculateStrengths(
        IEnumerable<CurrencyScore> currencyScores,
        IReadOnlyList<string>? currencyOrder = null)
    {
        var scores = currencyScores.ToList();
        var strengths = scores.Select(score =>
        {
            var raw = score.RawScore;
            return score with
            {
                Strength = raw is double value && double.IsFinite(value)
                    ? Math.Clamp(value, -10, 10)
                    : null
            };
        });

        return RankCurrencies(strengths, currencyOrder ?? CurrencyOrder);
    }

    private static IReadOnlyList<CurrencyScore> CalculateLegacyGoldStrengths(
        IEnumerable<CurrencyScore> currencyScores,
        IReadOnlyList<string> currencyOrder)
    {
        var scores = currencyScores.ToList();
        var availableRawScores = scores
            .Where(score => score.RawScore.HasValue)
            .Select(score => score.RawScore!.Value)
            .Order()
            .ToArray();

        if (availableRawScores.Length == 0)
        {
            return RankCurrencies(
                scores.Select(score => score with { Strength = null }),
                currencyOrder);
        }

        var middle = availableRawScores.Length % 2 == 0
            ? (availableRawScores[availableRawScores.Length / 2 - 1] +
                availableRawScores[availableRawScores.Length / 2]) / 2.0
            : availableRawScores[availableRawScores.Length / 2];
        var largestDeviation = availableRawScores.Max(score => Math.Abs(score - middle));
        var strengths = scores.Select(score => score with
        {
            Strength = score.RawScore is not double raw
                ? null
                : largestDeviation == 0
                    ? 0
                    : 10 * (raw - middle) / largestDeviation
        });

        return RankCurrencies(strengths, currencyOrder);
    }

    public static IReadOnlyList<PairScore> CalculatePairs(
        IEnumerable<CurrencyScore> currencyScores,
        IReadOnlyList<string>? currencies = null)
    {
        var currencyOrder = currencies ?? CurrencyOrder;
        var scoresByCurrency = currencyScores.ToDictionary(
            score => score.Currency,
            StringComparer.OrdinalIgnoreCase);
        var pairs = new List<PairScore>(currencyOrder.Count * (currencyOrder.Count - 1) / 2);

        for (var baseIndex = 0; baseIndex < currencyOrder.Count - 1; baseIndex++)
        {
            for (var quoteIndex = baseIndex + 1; quoteIndex < currencyOrder.Count; quoteIndex++)
            {
                var baseCurrency = currencyOrder[baseIndex];
                var quoteCurrency = currencyOrder[quoteIndex];
                if (!scoresByCurrency.TryGetValue(baseCurrency, out var baseScore) ||
                    !scoresByCurrency.TryGetValue(quoteCurrency, out var quoteScore))
                {
                    continue;
                }

                var pairScore = baseScore.Strength is double baseStrength &&
                    quoteScore.Strength is double quoteStrength
                    ? (baseStrength - quoteStrength) / 2.0
                    : (double?)null;
                var rawGap = baseScore.RawScore is double baseRaw &&
                    quoteScore.RawScore is double quoteRaw
                    ? Math.Abs(baseRaw - quoteRaw)
                    : (double?)null;
                var categoryDifferences = CategoryOrder.ToDictionary(
                    category => category,
                    category => Difference(
                        baseScore.CategoryScores.GetValueOrDefault(category),
                        quoteScore.CategoryScores.GetValueOrDefault(category)),
                    StringComparer.OrdinalIgnoreCase);
                var grade = GetQualityGrade(rawGap, baseScore.Coverage, quoteScore.Coverage);

                pairs.Add(new PairScore(
                    baseCurrency,
                    quoteCurrency,
                    baseScore.RawScore,
                    quoteScore.RawScore,
                    baseScore.Strength,
                    quoteScore.Strength,
                    rawGap,
                    pairScore,
                    grade,
                    GetBias(pairScore),
                    baseScore.Coverage,
                    quoteScore.Coverage,
                    categoryDifferences));
            }
        }

        return pairs
            .OrderBy(pair => pair.Score.HasValue ? 0 : 1)
            .ThenByDescending(pair => pair.Score)
            .ToArray();
    }

    public static IReadOnlyList<WeeklySetup> SelectSetups(
        IEnumerable<PairScore> pairs,
        IEnumerable<CurrencyScore> currencyScores,
        IReadOnlyList<string>? currencies = null,
        int setupLimit = 3)
    {
        var currencyOrder = currencies ?? CurrencyOrder;
        var scoresByCurrency = currencyScores.ToDictionary(
            score => score.Currency,
            StringComparer.OrdinalIgnoreCase);
        var currencyIndexes = currencyOrder
            .Select((currency, index) => (currency, index))
            .ToDictionary(item => item.currency, item => item.index, StringComparer.OrdinalIgnoreCase);
        var usedCurrencies = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var setups = new List<WeeklySetup>(setupLimit);

        foreach (var pair in pairs
            .Where(pair => pair.RawGap is >= 2)
            .OrderByDescending(pair => pair.RawGap)
            .ThenBy(pair => currencyIndexes.GetValueOrDefault(pair.BaseCurrency, int.MaxValue))
            .ThenBy(pair => currencyIndexes.GetValueOrDefault(pair.QuoteCurrency, int.MaxValue)))
        {
            if (setups.Count == setupLimit ||
                usedCurrencies.Contains(pair.BaseCurrency) ||
                usedCurrencies.Contains(pair.QuoteCurrency))
            {
                continue;
            }

            var baseCurrencyScore = scoresByCurrency[pair.BaseCurrency].RawScore!.Value;
            var quoteCurrencyScore = scoresByCurrency[pair.QuoteCurrency].RawScore!.Value;
            var buyCurrency = baseCurrencyScore >= quoteCurrencyScore
                ? pair.BaseCurrency
                : pair.QuoteCurrency;
            var sellCurrency = string.Equals(
                buyCurrency,
                pair.BaseCurrency,
                StringComparison.OrdinalIgnoreCase)
                ? pair.QuoteCurrency
                : pair.BaseCurrency;

            setups.Add(new WeeklySetup(pair, buyCurrency, sellCurrency));
            usedCurrencies.Add(pair.BaseCurrency);
            usedCurrencies.Add(pair.QuoteCurrency);
        }

        return setups;
    }

    public static string GetBias(double? score)
    {
        if (score is null)
        {
            return "No data";
        }

        return score.Value switch
        {
            >= 6 => "Very bullish",
            >= 2 => "Bullish",
            <= -6 => "Very bearish",
            <= -2 => "Bearish",
            _ => "Neutral"
        };
    }

    public static string GetQualityGrade(double? rawGap, int baseCoverage, int quoteCoverage)
    {
        if (rawGap >= 4 && baseCoverage >= 3 && quoteCoverage >= 3)
        {
            return "A";
        }
        if (rawGap >= 2)
        {
            return "B";
        }

        return "C";
    }

    public static DateTimeOffset GetWeekStartUtc(DateTimeOffset value)
    {
        var utcDate = value.UtcDateTime.Date;
        var daysSinceMonday = ((int)utcDate.DayOfWeek + 6) % 7;
        return new DateTimeOffset(utcDate.AddDays(-daysSinceMonday), TimeSpan.Zero);
    }

    public static DateTimeOffset GetNextDailyRefreshUtc(DateTimeOffset value) =>
        new(value.UtcDateTime.Date.AddDays(1), TimeSpan.Zero);

    public static IReadOnlyList<DateTimeOffset> GetRecentWeekStarts(
        DateTimeOffset referenceDate,
        int count = 13)
    {
        if (count < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(count), "At least one week is required.");
        }

        var currentWeek = GetWeekStartUtc(referenceDate);
        return Enumerable.Range(0, count)
            .Select(offset => currentWeek.AddDays(-7 * offset))
            .ToArray();
    }

    private static CurrencyScore CalculateWeeklyCurrencyScore(
        string currency,
        IReadOnlyCollection<EconomicEvent> eventsBeforeCutoff,
        IEnumerable<CentralBankArticle> news,
        DateTimeOffset cutoff)
    {
        var weekStart = cutoff.AddDays(-7);
        var fallbackStart = cutoff.AddDays(-35);
        var currencyReleases = eventsBeforeCutoff
            .Where(item => string.Equals(
                item.Currency,
                currency,
                StringComparison.OrdinalIgnoreCase))
            .Select(item => (Event: item, Date: ParseDate(item.Period)))
            .Where(row => row.Date is not null)
            .ToArray();
        var selectedReleases = new List<(EconomicEvent Event, DateTimeOffset Date, bool IsFallback)>();

        foreach (var group in currencyReleases.GroupBy(
            row => row.Event.Name,
            StringComparer.OrdinalIgnoreCase))
        {
            var releaseThisWeek = group
                .Where(row => row.Date!.Value >= weekStart)
                .OrderByDescending(row => row.Date)
                .FirstOrDefault();
            if (releaseThisWeek.Event is not null)
            {
                selectedReleases.Add((
                    releaseThisWeek.Event,
                    releaseThisWeek.Date!.Value,
                    false));
                continue;
            }

            var latestRelease = group
                .OrderByDescending(row => row.Date)
                .First();
            if (latestRelease.Date!.Value >= fallbackStart)
            {
                selectedReleases.Add((
                    latestRelease.Event,
                    latestRelease.Date.Value,
                    true));
            }
        }

        var categoryScores = CategoryOrder.ToDictionary(
            category => category,
            _ => (double?)null,
            StringComparer.OrdinalIgnoreCase);

        var newestRatedPolicy = news
            .Where(article => string.Equals(article.Currency, currency, StringComparison.OrdinalIgnoreCase))
            .Where(article => article.Stance.HasValue)
            .Select(article => (Article: article, Date: ParseDate(article.PublishedAt)))
            .Where(row => row.Date is not null && row.Date.Value < cutoff)
            .OrderByDescending(row => row.Date)
            .FirstOrDefault();
        if (newestRatedPolicy.Article is not null)
        {
            categoryScores["Policy"] = newestRatedPolicy.Article.Stance!.Value * 5.0;
        }

        var noNewDataIndicators = new List<string>();
        foreach (var category in CategoryOrder.Where(name => name != "Policy"))
        {
            var values = selectedReleases
                .Where(row => ReleaseSignalCalculator.GetDisplayCategory(row.Event) == category)
                .Select(row =>
                {
                    var score = ReleaseSignalCalculator.GetReleaseScore(
                        row.Event,
                        eventsBeforeCutoff);
                    return (
                        Score: score.HasValue
                            ? score.Value * (row.IsFallback ? 0.5 : 1.0)
                            : (double?)null,
                        Weight: GetImportance(row.Event.Name) * GetRecencyWeight(row.Date, cutoff),
                        row.IsFallback,
                        row.Event.Name);
                })
                .Where(row => row.Score.HasValue)
                .ToArray();

            noNewDataIndicators.AddRange(
                values.Where(row => row.IsFallback).Select(row => row.Name));

            var totalWeight = values.Sum(row => row.Weight);
            if (totalWeight > 0)
            {
                categoryScores[category] =
                    values.Sum(row => row.Score!.Value * row.Weight) / totalWeight;
            }
        }

        var coverage = CategoryWeights.Count(weight => categoryScores[weight.Category].HasValue);
        var availableWeights = CategoryWeights
            .Where(weight => categoryScores[weight.Category].HasValue)
            .ToArray();
        var rawScore = availableWeights.Length < 2
            ? (double?)null
            : availableWeights.Sum(weight =>
                categoryScores[weight.Category]!.Value * weight.Weight) /
                availableWeights.Sum(weight => weight.Weight);
        var releaseCount = selectedReleases.Count(row =>
            row.Event.ActualValue.HasValue && row.Event.ForecastValue.HasValue);

        return new CurrencyScore(
            currency,
            categoryScores,
            coverage,
            rawScore,
            null,
            releaseCount)
        {
            NoNewDataIndicators = noNewDataIndicators
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToArray()
        };
    }

    private static CurrencyScore CalculateCurrencyScore(
        string currency,
        IReadOnlyCollection<(EconomicEvent Event, DateTimeOffset? Date)> windowEvents,
        IReadOnlyCollection<EconomicEvent> eventsBeforeCutoff,
        IEnumerable<CentralBankArticle> news,
        DateTimeOffset cutoff)
    {
        var currencyEvents = windowEvents
            .Where(row => string.Equals(row.Event.Currency, currency, StringComparison.OrdinalIgnoreCase))
            .ToArray();
        var latestReleases = currencyEvents
            .GroupBy(row => row.Event.Name, StringComparer.OrdinalIgnoreCase)
            .Select(group => group.OrderByDescending(row => row.Date).First())
            .ToArray();
        var categoryScores = CategoryOrder.ToDictionary(
            category => category,
            _ => (double?)null,
            StringComparer.OrdinalIgnoreCase);

        var newestRatedPolicy = news
            .Where(article => string.Equals(article.Currency, currency, StringComparison.OrdinalIgnoreCase))
            .Where(article => article.Stance.HasValue)
            .Select(article => (Article: article, Date: ParseDate(article.PublishedAt)))
            .Where(row => row.Date is not null && row.Date.Value < cutoff)
            .OrderByDescending(row => row.Date)
            .FirstOrDefault();
        if (newestRatedPolicy.Article is not null)
        {
            categoryScores["Policy"] = newestRatedPolicy.Article.Stance!.Value * 5.0;
        }

        foreach (var category in CategoryOrder.Where(name => name != "Policy"))
        {
            var values = latestReleases
                .Where(row => ReleaseSignalCalculator.GetDisplayCategory(row.Event) == category)
                .Select(row => (
                    Score: GetLegacyGoldReleaseScore(row.Event, eventsBeforeCutoff),
                    Date: row.Date,
                    Importance: GetImportance(row.Event.Name)))
                .Where(row => row.Score.HasValue && row.Date is not null)
                .Select(row => (
                    Score: row.Score!.Value,
                    Weight: row.Importance * GetRecencyWeight(row.Date!.Value, cutoff)))
                .ToArray();

            var totalWeight = values.Sum(row => row.Weight);
            if (totalWeight > 0)
            {
                categoryScores[category] =
                    values.Sum(row => row.Score * row.Weight) / totalWeight;
            }
        }

        var coverage = CategoryWeights.Count(weight => categoryScores[weight.Category].HasValue);
        var availableWeights = CategoryWeights
            .Where(weight => categoryScores[weight.Category].HasValue)
            .ToArray();
        var rawScore = availableWeights.Length < 2
            ? (double?)null
            : availableWeights.Sum(weight =>
                categoryScores[weight.Category]!.Value * weight.Weight) /
                availableWeights.Sum(weight => weight.Weight);
        var releaseCount = currencyEvents.Count(row =>
            row.Event.ActualValue.HasValue && row.Event.ForecastValue.HasValue);

        return new CurrencyScore(
            currency,
            categoryScores,
            coverage,
            rawScore,
            null,
            releaseCount);
    }

    private static double? GetLegacyGoldReleaseScore(
        EconomicEvent item,
        IReadOnlyCollection<EconomicEvent> allEvents)
    {
        var signal = ReleaseSignalCalculator.GetSignal(item);
        if (signal == "neutral")
        {
            return 0;
        }
        if (signal is not ("better" or "worse"))
        {
            return null;
        }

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
        var surprise = Math.Abs(item.ActualValue!.Value - item.ForecastValue!.Value);
        var size = previousSurprises.Length < 3 || usual == 0
            ? 5
            : Math.Min(10, 5 * surprise / usual);

        return signal == "better" ? size : -size;
    }

    private static IReadOnlyList<CurrencyScore> RankCurrencies(
        IEnumerable<CurrencyScore> currencyScores,
        IReadOnlyList<string> currencyOrder)
    {
        var order = currencyOrder
            .Select((currency, index) => (currency, index))
            .ToDictionary(item => item.currency, item => item.index, StringComparer.OrdinalIgnoreCase);

        return currencyScores
            .OrderBy(score => score.RawScore.HasValue ? 0 : 1)
            .ThenByDescending(score => score.RawScore)
            .ThenBy(score => order.GetValueOrDefault(score.Currency, int.MaxValue))
            .ToArray();
    }

    private static IReadOnlyList<WeeklySetup> SelectSetups(
        IEnumerable<PairScore> pairs,
        IReadOnlyList<CurrencyScore> currencyScores,
        IReadOnlyList<string> currencyOrder) =>
        SelectSetups(pairs, currencyScores, currencyOrder, 3);

    private static double? Difference(double? baseValue, double? quoteValue) =>
        baseValue.HasValue && quoteValue.HasValue
            ? baseValue.Value - quoteValue.Value
            : null;

    private static DateTimeOffset? ParseDate(string? value) =>
        DateTimeOffset.TryParse(
            value,
            CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal,
            out var date)
            ? date.ToUniversalTime()
            : null;

    private static bool ContainsAny(string value, IEnumerable<string> terms) =>
        terms.Any(term => value.Contains(term, StringComparison.OrdinalIgnoreCase));

    private static YieldSignalComponent? CalculateYieldComponent(
        IEnumerable<TreasuryYieldObservation> observations,
        string seriesId,
        DateTimeOffset cutoff,
        bool calculateScore)
    {
        var cutoffDate = DateOnly.FromDateTime(cutoff.UtcDateTime);
        var values = observations
            .Where(item => string.Equals(item.SeriesId, seriesId, StringComparison.OrdinalIgnoreCase))
            .Where(item => item.ObservationDate < cutoffDate && double.IsFinite(item.Value))
            .GroupBy(item => item.ObservationDate)
            .Select(group => group.Last())
            .OrderBy(item => item.ObservationDate)
            .ToArray();
        if (values.Length == 0)
        {
            return null;
        }

        var latest = values[^1];
        var ageDays = cutoffDate.DayNumber - latest.ObservationDate.DayNumber;
        var isFresh = ageDays is >= 0 and <= 7;
        var fiveDayChange = values.Length > 5
            ? latest.Value - values[^6].Value
            : (double?)null;
        if (!isFresh || fiveDayChange is null || !calculateScore)
        {
            return new YieldSignalComponent(
                seriesId,
                latest.Value,
                latest.ObservationDate,
                fiveDayChange,
                null,
                null,
                isFresh);
        }

        if (values.Length < 65)
        {
            return new YieldSignalComponent(
                seriesId,
                latest.Value,
                latest.ObservationDate,
                fiveDayChange,
                null,
                null,
                true);
        }

        var firstChangeIndex = values.Length - 60;
        var usualChange = Enumerable.Range(firstChangeIndex, 60)
            .Average(index => Math.Abs(values[index].Value - values[index - 5].Value));
        var score = usualChange == 0
            ? 0
            : Math.Clamp(-5 * fiveDayChange.Value / usualChange, -10, 10);

        return new YieldSignalComponent(
            seriesId,
            latest.Value,
            latest.ObservationDate,
            fiveDayChange,
            usualChange,
            score,
            true);
    }

    private static string FormatExplanationNumber(double value) =>
        value.ToString("+0.0;-0.0;0.0", CultureInfo.InvariantCulture);

    private static string GetYieldDirection(double change) => change switch
    {
        < 0 => "falling",
        > 0 => "rising",
        _ => "unchanged"
    };

    private static string GetRealYieldCheck(double goldScore, double realYieldChange)
    {
        if (goldScore >= 2)
        {
            return realYieldChange switch
            {
                < 0 => "Supports gold direction",
                > 0 => "Conflicts (Watch only)",
                _ => "Neutral"
            };
        }

        if (goldScore <= -2)
        {
            return realYieldChange switch
            {
                > 0 => "Supports gold direction",
                < 0 => "Conflicts (Watch only)",
                _ => "Neutral"
            };
        }

        return "Neutral";
    }
}

public sealed record CurrencyScore(
    string Currency,
    IReadOnlyDictionary<string, double?> CategoryScores,
    int Coverage,
    double? RawScore,
    double? Strength,
    int ReleaseCount)
{
    public IReadOnlyList<string> NoNewDataIndicators { get; init; } = Array.Empty<string>();
}

public sealed record PairScore(
    string BaseCurrency,
    string QuoteCurrency,
    double? BaseRawScore,
    double? QuoteRawScore,
    double? BaseStrength,
    double? QuoteStrength,
    double? RawGap,
    double? Score,
    string Grade,
    string Bias,
    int BaseCoverage,
    int QuoteCoverage,
    IReadOnlyDictionary<string, double?> CategoryDifferences);

public sealed record WeeklySetup(
    PairScore Pair,
    string BuyCurrency,
    string SellCurrency)
{
    public string? Notice => Pair.Grade == "C" ? "Weak week: watch only" : null;
}

public sealed record GoldSignalWeights(
    double TwoYear = 0.35,
    double TenYear = 0.25,
    double UsdStrength = 0.40);

public sealed record YieldSignalComponent(
    string SeriesId,
    double LatestValue,
    DateOnly ObservationDate,
    double? FiveDayChange,
    double? UsualFiveDayChange,
    double? Score,
    bool IsFresh);

public sealed record GoldSignal(
    double? Score,
    string Bias,
    bool WatchOnly,
    double? UsdContribution,
    YieldSignalComponent? TwoYear,
    YieldSignalComponent? TenYear,
    YieldSignalComponent? RealYield,
    string RealYieldCheck,
    DateTimeOffset TimestampUtc,
    string Explanation);

public sealed record WeeklyAnalysis(
    DateTimeOffset CutoffUtc,
    DateTimeOffset WindowStartUtc,
    IReadOnlyList<CurrencyScore> CurrencyScores,
    IReadOnlyList<PairScore> Pairs,
    IReadOnlyList<WeeklySetup> Setups,
    GoldSignal GoldSignal);
