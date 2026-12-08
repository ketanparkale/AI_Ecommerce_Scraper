
namespace ProductIntelligence.Core.Products.Entities;

public class Product
{
    public Guid Id { get; private set; }
    public string ProductUrl { get; private set; } = string.Empty;
    public string Platform { get; private set; } = string.Empty;
    public string? ExternalProductId { get; private set; }
    public string Title { get; private set; } = string.Empty;
    public string? ImageUrl { get; private set; }

    public decimal? CurrentPrice { get; private set; }
    public decimal? MinPrice { get; private set; }
    public decimal? MaxPrice { get; private set; }

    public DateTime? LastPriceUpdatedAtUtc { get; private set; }

    public DateTime CreatedAtUtc { get; private set; }
    public DateTime UpdatedAtUtc { get; private set; }

    private Product() { }

    public Product(
        string productUrl,
        string platform,
        string title,
        string? externalProductId = null,
        string? imageUrl = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(productUrl);
        ArgumentException.ThrowIfNullOrWhiteSpace(platform);
        ArgumentException.ThrowIfNullOrWhiteSpace(title);

        Id = Guid.NewGuid();
        ProductUrl = productUrl.Trim();
        Platform = platform.Trim().ToLowerInvariant();
        Title = title.Trim();

        ExternalProductId = string.IsNullOrWhiteSpace(externalProductId)
            ? null
            : externalProductId.Trim();

        ImageUrl = imageUrl;

        CreatedAtUtc = UpdatedAtUtc = DateTime.UtcNow;
    }

    public void UpdateDetails(string title, string? imageUrl)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(title);

        Title = title.Trim();

        if (!string.IsNullOrWhiteSpace(imageUrl))
            ImageUrl = imageUrl.Trim();

        UpdatedAtUtc = DateTime.UtcNow;
    }

    public bool UpdatePriceObservation(decimal? newPrice)
    {
        if (newPrice < 0)
            throw new ArgumentOutOfRangeException(nameof(newPrice));

        if (!newPrice.HasValue)
            return false;

        bool changed = CurrentPrice != newPrice.Value;

        CurrentPrice = newPrice.Value;

        MinPrice = MinPrice.HasValue
            ? Math.Min(MinPrice.Value, newPrice.Value)
            : newPrice.Value;

        MaxPrice = MaxPrice.HasValue
            ? Math.Max(MaxPrice.Value, newPrice.Value)
            : newPrice.Value;

        LastPriceUpdatedAtUtc = DateTime.UtcNow;
        UpdatedAtUtc = DateTime.UtcNow;

        return changed;
    }
}
