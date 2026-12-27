using fontend.Services;
using Xunit;

namespace WeeklyDivergence.Tests;

public sealed class MacroSignalCalculatorTests
{
    [Theory]
    [InlineData(1.0, 2.0, 3.0, false, 10.0)]
    [InlineData(3.0, 2.0, 1.0, false, -10.0)]
    [InlineData(1.0, 3.0, 2.0, false, 0.0)]
    [InlineData(2.0, 2.0, 2.0, false, 0.0)]
    [InlineData(5.0, 4.0, 3.0, true, 10.0)]
    public void ScoreTrend_UsesStrictThreeReleaseDirection(
        double first,
        double second,
        double third,
        bool reverse,
        double expected)
    {
        var score = MacroSignalCalculator.ScoreTrend([first, second, third], reverse);

        Assert.Equal(expected, score);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    public void ScoreTrend_ReturnsMissingWithFewerThanThreeReleases(int count)
    {
        var score = MacroSignalCalculator.ScoreTrend(
            Enumerable.Range(1, count).Select(value => (double)value).ToArray());

        Assert.Null(score);
    }

    [Fact]
    public void Calculate_LeavesCurrencyAndPairsIncompleteWhenCategoriesAreMissing()
    {
        var analysis = MacroSignalCalculator.Calculate(
            [],
            new DateOnly(2026, 12, 31));

        Assert.All(analysis.Currencies, currency =>
        {
            Assert.Null(currency.TotalScore);
            Assert.Contains(currency.Categories.Values, category => category.Score is null);
        });
        Assert.All(analysis.Pairs, pair =>
        {
            Assert.Null(pair.Score);
            Assert.Null(pair.Bias);
        });
    }

    [Fact]
    public void Calculate_ReportsLatestActualDateEvenWhenIndicatorHasTooFewReleases()
    {
        var analysis = MacroSignalCalculator.Calculate(
            [Event(1, "Core PCE Price Index y/y", "USD", "2026-12-01", 2.5)],
            new DateOnly(2026, 12, 31));
        var usd = Assert.Single(analysis.Currencies, currency => currency.Currency.Code == "USD");

        Assert.Null(usd.TotalScore);
        Assert.Equal(new DateOnly(2026, 12, 1), usd.LatestDataDate);
    }

    [Fact]
    public void Calculate_ReversesUnemploymentAndUsesLatestThreeQuarterlyReleases()
    {
        var events = new[]
        {
            Event(1, "Unemployment Rate", "USD", "2026-01-15", 5.0),
            Event(2, "Unemployment Rate", "USD", "2026-02-15", 4.8),
            Event(3, "Unemployment Rate", "USD", "2026-03-15", 4.5),
            Event(4, "GDP q/q", "USD", "2025-10-01", 1.0),
            Event(5, "GDP q/q", "USD", "2026-01-01", 2.0),
            Event(6, "GDP q/q", "USD", "2026-04-01", 3.0),
            Event(7, "GDP q/q", "USD", "2026-04-01", 4.0),
            Event(8, "GDP q/q", "USD", "2026-07-01", 100.0)
        };

        var analysis = MacroSignalCalculator.Calculate(events, new DateOnly(2026, 6, 30));
        var usd = Assert.Single(analysis.Currencies, currency => currency.Currency.Code == "USD");
        var unemployment = Assert.Single(usd.Indicators, indicator => indicator.Name == "Unemployment");
        var gdp = Assert.Single(usd.Indicators, indicator => indicator.Name == "GDP");

        Assert.Equal(10, unemployment.Score);
        Assert.Equal(3, gdp.ReleasesUsed);
        Assert.Equal(10, gdp.Score);
        Assert.Equal(new DateOnly(2026, 4, 1), gdp.LatestDate);
    }

    [Fact]
    public void GetWeights_UsesEqualWeightsOrTheSelectedPriority()
    {
        var equalWeights = MacroSignalCalculator.GetWeights(null);
        var priorityWeights = MacroSignalCalculator.GetWeights(MacroCategory.Employment);

        Assert.All(equalWeights.Values, weight => Assert.Equal(25, weight));
        Assert.Equal(100, equalWeights.Values.Sum());
        Assert.Equal(40, priorityWeights[MacroCategory.Employment]);
        Assert.Equal(20, priorityWeights[MacroCategory.Inflation]);
        Assert.Equal(20, priorityWeights[MacroCategory.Growth]);
        Assert.Equal(20, priorityWeights[MacroCategory.InterestRate]);
        Assert.Equal(100, priorityWeights.Values.Sum());

        var prioritizedAnalysis = MacroSignalCalculator.Calculate(
            [],
            new DateOnly(2026, 12, 31),
            new Dictionary<string, MacroCategory?> { ["USD"] = MacroCategory.Employment });
        var usd = Assert.Single(
            prioritizedAnalysis.Currencies,
            currency => currency.Currency.Code == "USD");
        Assert.Equal(40, usd.Categories[MacroCategory.Employment].WeightPercent);
        Assert.Equal(20, usd.Categories[MacroCategory.Inflation].WeightPercent);
    }

    [Fact]
    public void Calculate_UsesBaseMinusQuoteForPairDirection()
    {
        var events = new List<EconomicEvent>();
        AddTrend(events, "USD", "Core PCE Price Index y/y", 1);
        AddTrend(events, "USD", "Nonfarm Payrolls", 1);
        AddTrend(events, "USD", "GDP q/q", 1);
        AddTrend(events, "USD", "Fed Interest Rate Decision", 1);
        AddTrend(events, "EUR", "HICP y/y", -1);
        AddTrend(events, "EUR", "Negotiated Wages y/y", -1);
        AddTrend(events, "EUR", "GDP q/q", -1);
        AddTrend(events, "EUR", "ECB Interest Rate Decision", -1);

        var analysis = MacroSignalCalculator.Calculate(events, new DateOnly(2026, 12, 31));
        var usdEur = Assert.Single(
            analysis.Pairs,
            pair => pair.BaseCurrency == "USD" && pair.QuoteCurrency == "EUR");

        Assert.Equal(10, usdEur.Score);
        Assert.Equal("Strong bullish", usdEur.Bias);
    }

    private static EconomicEvent Event(
        int id,
        string name,
        string currency,
        string period,
        double actual) =>
        new()
        {
            Id = id,
            Name = name,
            Currency = currency,
            Period = period,
            ActualValue = actual
        };

    private static void AddTrend(
        ICollection<EconomicEvent> events,
        string currency,
        string name,
        int direction)
    {
        var dates = new[] { "2026-01-01", "2026-04-01", "2026-07-01" };
        for (var index = 0; index < dates.Length; index++)
        {
            events.Add(Event(
                events.Count + 1,
                name,
                currency,
                dates[index],
                direction > 0 ? index + 1 : dates.Length - index));
        }
    }
}
