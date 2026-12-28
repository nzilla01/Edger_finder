using System.Globalization;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace fontend.Services;

public sealed class MarketDataClient(HttpClient httpClient)
{
    public Uri BaseAddress => httpClient.BaseAddress
        ?? throw new InvalidOperationException("The market data API base URL is not configured.");

    public Task<List<EconomicEvent>> GetEventsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<EconomicEvent>("api/events?limit=5000", cancellationToken);

    public Task<List<CentralBankArticle>> GetNewsAsync(CancellationToken cancellationToken = default) =>
        GetListAsync<CentralBankArticle>("api/news?limit=500", cancellationToken);

    public Task<List<TreasuryYieldObservation>> GetYieldsAsync(
        DateTimeOffset before,
        CancellationToken cancellationToken = default)
    {
        var date = before.UtcDateTime.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        return GetListAsync<TreasuryYieldObservation>(
            $"api/yields?before={date}&limit=2000",
            cancellationToken);
    }

    private async Task<List<T>> GetListAsync<T>(string endpoint, CancellationToken cancellationToken)
    {
        var result = await httpClient.GetFromJsonAsync<List<T>>(endpoint, cancellationToken);
        return result ?? throw new JsonException($"The API returned no JSON list for {endpoint}.");
    }
}

public sealed class EconomicEvent
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Category { get; set; } = "";
    public string Currency { get; set; } = "";
    public string Period { get; set; } = "";
    public string? Country { get; set; }
    public string? MeasurementPeriod { get; set; }
    public string? ReleaseDate { get; set; }
    public string? ReleaseTimestamp { get; set; }
    public string? Frequency { get; set; }

    [JsonPropertyName("actualValue")]
    public double? ActualValue { get; set; }

    [JsonPropertyName("forecastValue")]
    public double? ForecastValue { get; set; }

    [JsonPropertyName("previousValue")]
    public double? PreviousValue { get; set; }

    [JsonPropertyName("revisedPreviousValue")]
    public double? RevisedPreviousValue { get; set; }

    public string Unit { get; set; } = "";
    public string? Source { get; set; }
    public string? SourceUrl { get; set; }
    public bool? SeasonallyAdjusted { get; set; }
    public bool? Annualized { get; set; }
    public string? RetrievedAt { get; set; }
    public string? RevisionStatus { get; set; }
    public bool IsApproved { get; set; } = true;
}

public sealed class CentralBankArticle
{
    public int Id { get; set; }
    public string Currency { get; set; } = "";
    public string Title { get; set; } = "";

    [JsonPropertyName("publishedAt")]
    public string PublishedAt { get; set; } = "";

    public string? Link { get; set; }
    public string Summary { get; set; } = "";
    public int? Stance { get; set; }
}

public sealed class TreasuryYieldObservation
{
    [JsonPropertyName("seriesId")]
    public string SeriesId { get; set; } = "";

    [JsonPropertyName("observationDate")]
    public DateOnly ObservationDate { get; set; }

    public double Value { get; set; }
    public string? Source { get; set; }
    public string? SourceUrl { get; set; }
    public string? RetrievedAt { get; set; }
}
