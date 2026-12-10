
using ProductIntelligence.Core.Notifications.Enums;

namespace ProductIntelligence.Core.Notifications.DTOs;

public class NotificationResponseDto
{
    public Guid Id { get; set; }

    public NotificationType Type { get; set; }

    public string Title { get; set; } = string.Empty;

    public string Message { get; set; } = string.Empty;

    public bool IsRead { get; set; }

    public DateTimeOffset CreatedAtUtc { get; set; }

    // Product information
    public Guid ProductId { get; set; }

    public string ProductTitle { get; set; } = string.Empty;

    public string? ProductImageUrl { get; set; }

    public string ProductUrl { get; set; } = string.Empty;

    // Watched variant information
    public Guid? ProductVariantId { get; set; }

    public string? Size { get; set; }

    public string? Color { get; set; }
}
