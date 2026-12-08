using System.ComponentModel.DataAnnotations;
using ProductIntelligence.Core.Products.DTOs;

namespace ProductIntelligence.Core.Watches.DTOs;

public class CreateProductWatchRequestDto
{
    [Required]
    public string ProductUrl { get; set; } = string.Empty;

    [Required]
    public ScrapedProductDto Product { get; set; } = null!;

    public string Size { get; set; } = string.Empty;

    public string? Color { get; set; }

    public decimal? TargetPrice { get; set; }

    public bool MonitorPrice { get; set; }

    public bool MonitorAvailability { get; set; }

    public string? ImgUrl { get; set; }
}