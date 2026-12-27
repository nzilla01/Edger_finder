using fontend.Services;
using Xunit;

namespace fontend.Tests;

public sealed class WeeklySignalCalculatorTests
{
    private static readonly DateTimeOffset Cutoff =
        DateTimeOffset.Parse("2026-12-21T00:00:00Z");

    [Fact]
    public void WeeklyWindowExcludesReleasesOnOrAfterMondayCutoff()
    {
        var events = new[]
        {
            Event("CPI", "EUR", "2026-09-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-12-20", 102, 100, "Inflation"),
            Event("CPI", "EUR", "2026-12-21", 110, 100, "Inflation"),
            Event("GDP", "EUR", "2026-12-22", 110, 100, "Growth"),
            Event("Retail Sales", "EUR", "2026-09-21", 110, 100, "Growth")
        };

        var analysis = WeeklySignalCalculator.Calculate(
            events,
            Array.Empty<CentralBankArticle>(),
            Cutoff,
            ["EUR"]);

        var eur = Assert.Single(analysis.CurrencyScores);
        Assert.Equal(1, eur.ReleaseCount);
        Assert.Equal(10, eur.CategoryScores["Inflation"]);
        Assert.Null(eur.CategoryScores["Growth"]);
        Assert.Null(eur.RawScore);
        Assert.Empty(eur.NoNewDataIndicators);
    }

    [Fact]
    public void ReleaseScoreRequiresAtLeastThreePastSurprises()
    {
        var pastReleases = new[]
        {
            Event("CPI", "EUR", "2026-09-14", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-14", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-14", 101, 100, "Inflation")
        };
        var currentRelease = Event("CPI", "EUR", "2026-12-14", 102, 100, "Inflation");

        Assert.Null(ReleaseSignalCalculator.GetReleaseScore(
            currentRelease,
            pastReleases.Take(2).Append(currentRelease).ToArray()));
        Assert.Equal(10, ReleaseSignalCalculator.GetReleaseScore(
            currentRelease,
            pastReleases.Append(currentRelease).ToArray()));
        Assert.Null(ReleaseSignalCalculator.GetReleaseScore(
            Event("CPI", "EUR", "2026-12-14", 100, 100, "Inflation"),
            pastReleases.Take(2).Append(
                Event("CPI", "EUR", "2026-12-14", 100, 100, "Inflation")).ToArray()));
    }

    [Fact]
    public void WeeklyFallbackUsesAndLabelsAReleaseExactly35DaysOldAtHalfScore()
    {
        var events = new[]
        {
            Event("CPI", "EUR", "2026-08-16", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-09-16", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-16", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-16", 102, 100, "Inflation")
        };

        var analysis = WeeklySignalCalculator.Calculate(
            events,
            Array.Empty<CentralBankArticle>(),
            Cutoff,
            ["EUR"]);

        var eur = Assert.Single(analysis.CurrencyScores);
        Assert.Equal(1, eur.ReleaseCount);
        Assert.Equal(5, eur.CategoryScores["Inflation"]);
        Assert.Equal(new[] { "CPI" }, eur.NoNewDataIndicators);
    }

    [Fact]
    public void WeeklyFallbackExcludesARelease36DaysOld()
    {
        var events = new[]
        {
            Event("CPI", "EUR", "2026-08-15", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-09-15", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-15", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-15", 102, 100, "Inflation")
        };

        var analysis = WeeklySignalCalculator.Calculate(
            events,
            Array.Empty<CentralBankArticle>(),
            Cutoff,
            ["EUR"]);

        var eur = Assert.Single(analysis.CurrencyScores);
        Assert.Equal(0, eur.ReleaseCount);
        Assert.Null(eur.CategoryScores["Inflation"]);
        Assert.Empty(eur.NoNewDataIndicators);
    }

    [Fact]
    public void WeekOptionsUseMondayMidnightUtc()
    {
        var sunday = DateTimeOffset.Parse("2026-12-20T23:59:59Z");
        var monday = DateTimeOffset.Parse("2026-12-21T00:00:00Z");
        var starts = WeeklySignalCalculator.GetRecentWeekStarts(monday, 3);

        Assert.Equal(
            DateTimeOffset.Parse("2026-12-14T00:00:00Z"),
            WeeklySignalCalculator.GetWeekStartUtc(sunday));
        Assert.Equal(monday, WeeklySignalCalculator.GetWeekStartUtc(monday));
        Assert.Equal(
            new[]
            {
                DateTimeOffset.Parse("2026-12-21T00:00:00Z"),
                DateTimeOffset.Parse("2026-12-14T00:00:00Z"),
                DateTimeOffset.Parse("2026-12-07T00:00:00Z")
            },
            starts);
    }

    [Fact]
    public void DailyRefreshBoundaryIsNextUtcMidnight()
    {
        var localTime = DateTimeOffset.Parse("2026-12-26T18:59:00-05:00");

        Assert.Equal(
            DateTimeOffset.Parse("2026-12-27T00:00:00Z"),
            WeeklySignalCalculator.GetNextDailyRefreshUtc(localTime));
    }

    [Fact]
    public void GoldSignalIsBullishWhenNominalAndRealYieldsFallAndUsdIsWeak()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(-0.02, -0.02, -0.02),
            usdStrength: -4,
            Cutoff);

        Assert.Equal(4.6, signal.Score!.Value, 5);
        Assert.Equal("Bullish", signal.Bias);
        Assert.False(signal.WatchOnly);
        Assert.Equal("Supports gold direction", signal.RealYieldCheck);
        Assert.Equal(Cutoff, signal.TimestampUtc);
        Assert.Equal(5, signal.TwoYear!.Score!.Value, 5);
        Assert.Equal(5, signal.TenYear!.Score!.Value, 5);
    }

    [Fact]
    public void GoldSignalIsBearishWhenNominalAndRealYieldsRiseAndUsdIsStrong()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(0.02, 0.02, 0.02),
            usdStrength: 4,
            Cutoff);

        Assert.Equal(-4.6, signal.Score!.Value, 5);
        Assert.Equal("Bearish", signal.Bias);
        Assert.False(signal.WatchOnly);
        Assert.Equal("Supports gold direction", signal.RealYieldCheck);
    }

    [Fact]
    public void ConflictingRealYieldMarksGoldSignalWatchOnlyWithoutChangingScore()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(-0.02, -0.02, 0.02),
            usdStrength: -4,
            Cutoff);

        Assert.Equal(4.6, signal.Score!.Value, 5);
        Assert.Equal("Conflicts (Watch only)", signal.RealYieldCheck);
        Assert.True(signal.WatchOnly);
    }

    [Fact]
    public void OpposingNominalYieldChangesOffsetInGoldScore()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(-0.02, 0.02, -0.02),
            usdStrength: 0,
            Cutoff);

        Assert.Equal(0.5, signal.Score!.Value, 5);
        Assert.Equal("Neutral", signal.Bias);
        Assert.Equal("Neutral", signal.RealYieldCheck);
    }

    [Fact]
    public void FlatYieldsAndUsdProduceNeutralGoldSignal()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(0, 0, 0),
            usdStrength: 0,
            Cutoff);

        Assert.Equal(0, signal.Score);
        Assert.Equal("Neutral", signal.Bias);
        Assert.False(signal.WatchOnly);
        Assert.Equal("Neutral", signal.RealYieldCheck);
        Assert.Equal(0, signal.TwoYear!.Score);
        Assert.Equal(0, signal.TenYear!.Score);
    }

    [Fact]
    public void MissingRealYieldOnlyRemovesTheCheckNotTheWeightedGoldScore()
    {
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(-0.02, -0.02, -0.02)
                .Where(item => item.SeriesId != "DFII10"),
            usdStrength: -4,
            Cutoff);

        Assert.Equal(4.6, signal.Score!.Value, 5);
        Assert.Equal("Bullish", signal.Bias);
        Assert.Equal("No data", signal.RealYieldCheck);
        Assert.False(signal.WatchOnly);
    }

    [Fact]
    public void MissingOrStaleYieldDataProducesNoGoldScore()
    {
        var missingTenYear = YieldSet(-0.02, -0.02, -0.02)
            .Where(item => item.SeriesId != "DGS10");
        var missingSignal = WeeklySignalCalculator.CalculateGoldSignal(
            missingTenYear,
            usdStrength: -4,
            Cutoff);
        var staleSignal = WeeklySignalCalculator.CalculateGoldSignal(
            YieldSet(-0.02, -0.02, -0.02, latestDayOffset: 8),
            usdStrength: -4,
            Cutoff);

        Assert.Null(missingSignal.Score);
        Assert.Equal("No data", missingSignal.Bias);
        Assert.Contains("DGS10", missingSignal.Explanation);
        Assert.Null(staleSignal.Score);
        Assert.Equal("No data", staleSignal.Bias);
        Assert.Contains("DGS2", staleSignal.Explanation);
    }

    [Fact]
    public void GoldWeightsAreConfigurableAndCutoffDayObservationsAreExcluded()
    {
        var yields = YieldSet(-0.02, 0.02, -0.02).Concat(
        [
            new TreasuryYieldObservation
            {
                SeriesId = "DGS2",
                ObservationDate = DateOnly.FromDateTime(Cutoff.UtcDateTime),
                Value = 100
            }
        ]);
        var signal = WeeklySignalCalculator.CalculateGoldSignal(
            yields,
            usdStrength: 0,
            Cutoff,
            new GoldSignalWeights(TwoYear: 1, TenYear: 0, UsdStrength: 0));

        Assert.Equal(5, signal.Score!.Value, 5);
        Assert.Equal(0, signal.UsdContribution);
        Assert.Equal(5, signal.TwoYear!.Score!.Value, 5);
    }

    [Fact]
    public void WeeklyScoreUsesOnlyLatestEligibleReleaseAndPreCutoffPolicy()
    {
        var events = new[]
        {
            Event("CPI", "EUR", "2026-09-14", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-14", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-14", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-12-14", 105, 103, "Inflation"),
            Event("Price Index", "EUR", "2026-12-07", 99, 100, "Inflation"),
            Event("Unemployment Rate", "EUR", "2026-12-14", 3.5, 4.0, "Employment"),
            Event("GDP", "EUR", "2026-12-21", 10, 8, "Growth"),
            Event("CPI", "EUR", "2026-12-22", 120, 100, "Inflation")
        };
        var news = new[]
        {
            new CentralBankArticle
            {
                Currency = "EUR",
                PublishedAt = "2026-12-20T23:00:00Z",
                Stance = 2
            },
            new CentralBankArticle
            {
                Currency = "EUR",
                PublishedAt = "2026-12-21T00:00:00Z",
                Stance = -2
            }
        };

        var analysis = WeeklySignalCalculator.Calculate(events, news, Cutoff, ["EUR"]);
        var eur = Assert.Single(analysis.CurrencyScores);

        Assert.Equal(3, WeeklySignalCalculator.GetImportance("Core CPI"));
        Assert.Equal(3, WeeklySignalCalculator.GetImportance("Unemployment Rate"));
        Assert.Equal(1, WeeklySignalCalculator.GetImportance("Trade Balance"));
        Assert.Equal(0.5, WeeklySignalCalculator.GetRecencyWeight(
            Cutoff.AddDays(-21),
            Cutoff), 10);
        Assert.Equal(2, eur.Coverage);
        Assert.Equal(3, eur.ReleaseCount);
        Assert.Equal(10, eur.CategoryScores["Inflation"]);
        Assert.Equal(10, eur.CategoryScores["Policy"]);
        Assert.Equal(10, eur.RawScore);
        Assert.Empty(eur.NoNewDataIndicators);
    }

    [Fact]
    public void StrengthUsesClampedRawScoreAndPairUsesHalfStrengthDifference()
    {
        var currencies = new[]
        {
            Currency("EUR", 1, 3),
            Currency("GBP", 3, 3),
            Currency("AUD", 5, 3)
        };

        var strengthened = WeeklySignalCalculator.CalculateStrengths(currencies, ["EUR", "GBP", "AUD"]);
        var eur = strengthened.Single(score => score.Currency == "EUR");
        var gbp = strengthened.Single(score => score.Currency == "GBP");
        var aud = strengthened.Single(score => score.Currency == "AUD");

        Assert.Equal(1, eur.Strength);
        Assert.Equal(3, gbp.Strength);
        Assert.Equal(5, aud.Strength);

        var pairs = WeeklySignalCalculator.CalculatePairs(
            strengthened,
            ["EUR", "GBP", "AUD"]);
        var eurAud = Assert.Single(pairs, pair =>
            pair.BaseCurrency == "EUR" && pair.QuoteCurrency == "AUD");
        Assert.Equal(-2, eurAud.Score);
        Assert.Equal(-4, eurAud.CategoryDifferences["Policy"]);

        var clamped = WeeklySignalCalculator.CalculateStrengths(
            [Currency("HIGH", 20, 2), Currency("LOW", -20, 2)],
            ["HIGH", "LOW"]);
        Assert.Equal(10, clamped.Single(score => score.Currency == "HIGH").Strength);
        Assert.Equal(-10, clamped.Single(score => score.Currency == "LOW").Strength);

        Assert.Equal("Very bullish", WeeklySignalCalculator.GetBias(6));
        Assert.Equal("Bullish", WeeklySignalCalculator.GetBias(2));
        Assert.Equal("Neutral", WeeklySignalCalculator.GetBias(1.9));
        Assert.Equal("Neutral", WeeklySignalCalculator.GetBias(-1.9));
        Assert.Equal("Bearish", WeeklySignalCalculator.GetBias(-2));
        Assert.Equal("Very bearish", WeeklySignalCalculator.GetBias(-6));
    }

    [Fact]
    public void FullAnalysisUsesRawCurrencyStrengths()
    {
        var events = new[]
        {
            Event("CPI", "EUR", "2026-09-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-10-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-11-20", 101, 100, "Inflation"),
            Event("CPI", "EUR", "2026-12-20", 102, 100, "Inflation"),
            Event("Unemployment Rate", "EUR", "2026-09-20", 5, 4, "Employment"),
            Event("Unemployment Rate", "EUR", "2026-10-20", 5, 4, "Employment"),
            Event("Unemployment Rate", "EUR", "2026-11-20", 5, 4, "Employment"),
            Event("Unemployment Rate", "EUR", "2026-12-20", 3, 4, "Employment"),
            Event("CPI", "USD", "2026-09-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-10-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-11-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-12-20", 98, 100, "Inflation"),
            Event("Unemployment Rate", "USD", "2026-09-20", 3, 4, "Employment"),
            Event("Unemployment Rate", "USD", "2026-10-20", 3, 4, "Employment"),
            Event("Unemployment Rate", "USD", "2026-11-20", 3, 4, "Employment"),
            Event("Unemployment Rate", "USD", "2026-12-20", 5, 4, "Employment")
        };
        var analysis = WeeklySignalCalculator.Calculate(
            events,
            Array.Empty<CentralBankArticle>(),
            Cutoff,
            ["EUR", "USD"]);
        var eur = Assert.Single(analysis.CurrencyScores, score => score.Currency == "EUR");
        var usd = Assert.Single(analysis.CurrencyScores, score => score.Currency == "USD");
        var pair = Assert.Single(analysis.Pairs);

        Assert.Equal(7.5, eur.RawScore);
        Assert.Equal(-7.5, usd.RawScore);
        Assert.Equal(7.5, eur.Strength);
        Assert.Equal(-7.5, usd.Strength);
        Assert.Equal(7.5, pair.Score);
        Assert.Equal("Very bullish", pair.Bias);

        var equalStrengths = WeeklySignalCalculator.CalculateStrengths(
            [Currency("EUR", 4, 2), Currency("GBP", 4, 2)],
            ["EUR", "GBP"]);
        Assert.All(equalStrengths, score => Assert.Equal(4, score.Strength));
    }

    [Fact]
    public void NoSetupsAreReturnedWhenEveryRawGapIsBelowTwo()
    {
        var currencies = new[]
        {
            Currency("EUR", 1, 2),
            Currency("GBP", 2, 2)
        };
        var strengths = WeeklySignalCalculator.CalculateStrengths(currencies, ["EUR", "GBP"]);
        var pairs = WeeklySignalCalculator.CalculatePairs(strengths, ["EUR", "GBP"]);

        Assert.Empty(WeeklySignalCalculator.SelectSetups(pairs, strengths, ["EUR", "GBP"]));
    }

    [Fact]
    public void CurrencyStrengthChangesDoNotChangeLegacyGoldUsdInput()
    {
        var events = new[]
        {
            Event("CPI", "USD", "2026-09-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-10-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-11-20", 101, 100, "Inflation"),
            Event("CPI", "USD", "2026-12-20", 102, 100, "Inflation"),
            Event("GDP", "USD", "2026-09-20", 101, 100, "Growth"),
            Event("GDP", "USD", "2026-10-20", 101, 100, "Growth"),
            Event("GDP", "USD", "2026-11-20", 101, 100, "Growth"),
            Event("GDP", "USD", "2026-12-20", 102, 100, "Growth")
        };

        var analysis = WeeklySignalCalculator.Calculate(
            events,
            Array.Empty<CentralBankArticle>(),
            Cutoff,
            ["USD"],
            YieldSet(0, 0, 0));

        Assert.Equal(10, Assert.Single(analysis.CurrencyScores).Strength);
        Assert.Equal(0, analysis.GoldSignal.UsdContribution);
    }

    [Fact]
    public void QualityGradeUsesRawGapAndBothCurrencyCoverage()
    {
        Assert.Equal("A", WeeklySignalCalculator.GetQualityGrade(4, 3, 3));
        Assert.Equal("B", WeeklySignalCalculator.GetQualityGrade(4, 2, 3));
        Assert.Equal("B", WeeklySignalCalculator.GetQualityGrade(2, 1, 1));
        Assert.Equal("C", WeeklySignalCalculator.GetQualityGrade(1.99, 4, 4));
        Assert.Equal("C", WeeklySignalCalculator.GetQualityGrade(null, 4, 4));
    }

    [Fact]
    public void SetupsUseLargestGapsWithoutReusingCurrenciesAndMarkGradeCAsWatchOnly()
    {
        var order = new[] { "EUR", "GBP", "AUD", "NZD", "USD", "CAD" };
        var currencies = new[]
        {
            Currency("EUR", 5, 3),
            Currency("GBP", 4, 3),
            Currency("AUD", 2, 3),
            Currency("NZD", 0, 3),
            Currency("USD", -3, 3),
            Currency("CAD", -4, 3)
        };
        var strengths = WeeklySignalCalculator.CalculateStrengths(currencies, order);
        var pairs = WeeklySignalCalculator.CalculatePairs(strengths, order);
        var setups = WeeklySignalCalculator.SelectSetups(pairs, strengths, order);
        var usedCurrencies = setups
            .SelectMany(setup => new[] { setup.BuyCurrency, setup.SellCurrency })
            .ToArray();

        Assert.Equal(3, setups.Count);
        Assert.Equal(new[] { "EUR/CAD", "GBP/USD", "AUD/NZD" },
            setups.Select(setup => $"{setup.Pair.BaseCurrency}/{setup.Pair.QuoteCurrency}"));
        Assert.Equal(usedCurrencies.Length, usedCurrencies.Distinct(StringComparer.OrdinalIgnoreCase).Count());
        Assert.True(setups.Zip(setups.Skip(1), (left, right) =>
            left.Pair.RawGap!.Value >= right.Pair.RawGap!.Value).All(value => value));
        Assert.Equal("EUR", setups[0].BuyCurrency);
        Assert.Equal("CAD", setups[0].SellCurrency);
        Assert.Equal(9, setups[0].Pair.CategoryDifferences["Policy"]);
        Assert.Equal("AUD", setups[2].BuyCurrency);
        Assert.Equal("NZD", setups[2].SellCurrency);

        var weakPair = Assert.Single(pairs, pair =>
            pair.BaseCurrency == "EUR" && pair.QuoteCurrency == "GBP");
        var weakSetup = new WeeklySetup(weakPair, "EUR", "GBP");
        Assert.Equal("C", weakSetup.Pair.Grade);
        Assert.Equal("Weak week: watch only", weakSetup.Notice);
    }

    private static EconomicEvent Event(
        string name,
        string currency,
        string date,
        double actual,
        double forecast,
        string category) =>
        new()
        {
            Name = name,
            Currency = currency,
            Period = date,
            ActualValue = actual,
            ForecastValue = forecast,
            Category = category
        };

    private static CurrencyScore Currency(string currency, double rawScore, int coverage)
    {
        var categories = WeeklySignalCalculator.CategoryOrder.ToDictionary(
            category => category,
            _ => (double?)rawScore,
            StringComparer.OrdinalIgnoreCase);
        return new CurrencyScore(currency, categories, coverage, rawScore, null, 0);
    }

    private static IEnumerable<TreasuryYieldObservation> YieldSet(
        double twoYearDailyChange,
        double tenYearDailyChange,
        double realYieldDailyChange,
        int latestDayOffset = 3) =>
        YieldSeries("DGS2", 4, twoYearDailyChange, latestDayOffset)
            .Concat(YieldSeries("DGS10", 5, tenYearDailyChange, latestDayOffset))
            .Concat(YieldSeries("DFII10", 2, realYieldDailyChange, latestDayOffset));

    private static IEnumerable<TreasuryYieldObservation> YieldSeries(
        string seriesId,
        double startValue,
        double dailyChange,
        int latestDayOffset)
    {
        var dates = new List<DateOnly>();
        var day = DateOnly.FromDateTime(Cutoff.UtcDateTime).AddDays(-latestDayOffset);
        while (dates.Count < 65)
        {
            if (day.DayOfWeek is not DayOfWeek.Saturday and not DayOfWeek.Sunday)
            {
                dates.Add(day);
            }
            day = day.AddDays(-1);
        }

        dates.Reverse();
        return dates.Select((date, index) => new TreasuryYieldObservation
        {
            SeriesId = seriesId,
            ObservationDate = date,
            Value = startValue + index * dailyChange
        });
    }
}
