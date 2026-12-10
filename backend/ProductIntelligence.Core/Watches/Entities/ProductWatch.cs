
using ProductIntelligence.Core.Products.Entities;

namespace ProductIntelligence.Core.Watches.Entities;

public class ProductWatch
{
    public Guid Id { get; private set; }

    public Guid UserId { get; private set; }

    public Guid ProductId { get; private set; }
    public Product Product { get; private set; } = null!;

    public Guid? ProductVariantId { get; private set; }
    public ProductVariant? ProductVariant { get; private set; }

    public decimal? TargetPrice { get; private set; }

    public bool MonitorPrice { get; private set; }
    public bool MonitorAvailability { get; private set; }

    public bool PriceConditionMet { get; private set; }
    public bool AvailabilityConditionMet { get; private set; }

    public bool IsActive { get; private set; }

    // True when a one-time watch condition has been satisfied.
    // This distinguishes a triggered watch from a manually paused watch.
    public bool IsTriggered { get; private set; }

    public DateTime CreatedAtUtc { get; private set; }
    public DateTime? LastCheckedAtUtc { get; private set; }
    public DateTime? LastNotifiedAtUtc { get; private set; }

    private ProductWatch() { }

    public ProductWatch(
        Guid userId,
        Guid productId,
        Guid? productVariantId,
        decimal? targetPrice,
        bool monitorPrice,
        bool monitorAvailability)
    {
        if (userId == Guid.Empty)
            throw new ArgumentException("Invalid user ID.", nameof(userId));

        if (productId == Guid.Empty)
            throw new ArgumentException("Invalid product ID.", nameof(productId));

        if (monitorPrice && !targetPrice.HasValue)
            throw new ArgumentException(
                "Target price is required when price monitoring is enabled.");

        if (targetPrice < 0)
            throw new ArgumentOutOfRangeException(nameof(targetPrice));

        if (!monitorPrice && !monitorAvailability)
            throw new ArgumentException(
                "At least one monitoring condition must be enabled.");

        // Availability monitoring always needs a specific variant.
        if (monitorAvailability && !productVariantId.HasValue)
            throw new ArgumentException(
                "A product variant is required for availability monitoring.");

        Id = Guid.NewGuid();
        UserId = userId;
        ProductId = productId;
        ProductVariantId = productVariantId;

        TargetPrice = targetPrice;
        MonitorPrice = monitorPrice;
        MonitorAvailability = monitorAvailability;

        IsActive = true;
        IsTriggered = false;

        CreatedAtUtc = DateTime.UtcNow;
    }

    public bool ShouldNotifyPrice(decimal currentPrice)
    {
        if (!MonitorPrice || !TargetPrice.HasValue)
            return false;

        bool conditionMet = currentPrice <= TargetPrice.Value;

        // Notify only when the condition changes from false to true.
        // This also handles the first monitoring check.
        bool shouldNotify = !PriceConditionMet && conditionMet;

        PriceConditionMet = conditionMet;

        return shouldNotify;
    }

    public bool ShouldNotifyAvailability(bool isAvailable)
    {
        if (!MonitorAvailability)
            return false;

        bool conditionMet = isAvailable;

        // Notify only when the variant becomes available.
        // This also handles the first monitoring check.
        bool shouldNotify = !AvailabilityConditionMet && conditionMet;

        AvailabilityConditionMet = conditionMet;

        return shouldNotify;
    }

    public void MarkChecked()
    {
        LastCheckedAtUtc = DateTime.UtcNow;
    }

    // Retained for compatibility with existing callers.
    // This method records notification time but does not complete the watch.
    public void MarkNotified()
    {
        LastNotifiedAtUtc = DateTime.UtcNow;
    }

    // Completes a one-time watch after its condition is satisfied.
    public void MarkTriggered()
    {
        if (IsTriggered)
            return;

        IsTriggered = true;
        IsActive = false;
        LastNotifiedAtUtc = DateTime.UtcNow;
    }

    // Manually pause an active watch.
    public void Pause()
    {
        if (IsTriggered)
            return;

        IsActive = false;
    }

    // Resume only watches that were manually paused.
    // A triggered one-time watch cannot be resumed.
    public void Resume()
    {
        if (IsTriggered)
            throw new InvalidOperationException(
                "A triggered watch cannot be resumed. Create a new watch instead.");

        IsActive = true;
    }
}
