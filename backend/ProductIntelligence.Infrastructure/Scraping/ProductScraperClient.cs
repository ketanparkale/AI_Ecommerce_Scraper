using System.Net.Http.Json;
using ProductIntelligence.Core.Products.DTOs;
using ProductIntelligence.Core.Products.Interfaces;

namespace ProductIntelligence.Infrastructure.Scraping;

public class ProductScraperClient : IProductScraperClient
{
    private readonly HttpClient _httpClient;

    public ProductScraperClient(HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<ScrapedProductDto> ScrapeProductAsync(
        string productUrl,
        CancellationToken cancellationToken = default,
        IReadOnlyCollection<string>? variantPids = null)
    {
        var query = new List<string>
        {
            $"product_url={Uri.EscapeDataString(productUrl)}"
        };

        if (variantPids is { Count: > 0 })
        {
            query.AddRange(
                variantPids
                    .Where(pid => !string.IsNullOrWhiteSpace(pid))
                    .Distinct(StringComparer.OrdinalIgnoreCase)
                    .Select(pid => $"variant_pids={Uri.EscapeDataString(pid)}")
            );
        }

        var requestUrl = $"scrape/product?{string.Join("&", query)}";

        using var response = await _httpClient.GetAsync(
            requestUrl,
            cancellationToken
        );

        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<ScrapedProductDto>(
            cancellationToken: cancellationToken
        );

        return result ?? throw new InvalidOperationException(
            "Python scraper returned an empty response."
        );
    }
}