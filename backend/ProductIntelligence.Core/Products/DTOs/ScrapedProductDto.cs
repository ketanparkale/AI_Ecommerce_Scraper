
namespace ProductIntelligence.Core.Products.DTOs;

public class ScrapedProductDto
{
    public string Title { get; set; } = string.Empty;

    public string? Brand { get; set; }

    public string? ImageUrl { get; set; }

    public decimal? CurrentPrice { get; set; }

    public List<ColorVariantDto> Colors { get; set; } = [];
}
