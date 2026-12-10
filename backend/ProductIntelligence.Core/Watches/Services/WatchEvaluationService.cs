
using ProductIntelligence.Core.Products.Interfaces;
using ProductIntelligence.Core.Watches.DTOs;

namespace ProductIntelligence.Core.Watches.Services;

public class WatchEvaluationService
{
    private readonly IProductWatchRepository _watchRepository;

    public WatchEvaluationService(IProductWatchRepository watchRepository)
    {
        _watchRepository = watchRepository;
    }

    public async Task<List<WatchTrigger>> EvaluateProductAsync(
        Guid productId,
        CancellationToken cancellationToken = default)
    {
        var watches = await _watchRepository.GetActiveByProductIdAsync(
            productId,
            cancellationToken);

        var triggers = new List<WatchTrigger>();

        foreach (var watch in watches)
        {
            // Defensive check: the repository should return active watches only.
            if (!watch.IsActive || watch.IsTriggered)
                continue;

            var generatedNotification = false;

            if (watch.ProductVariantId.HasValue)
            {
                // A variant-level watch must have its navigation loaded.
                var variant = watch.ProductVariant
                    ?? throw new InvalidOperationException(
                        $"Product variant {watch.ProductVariantId} was not loaded " +
                        $"for watch {watch.Id}.");

                if (watch.MonitorPrice &&
                    variant.CurrentPrice.HasValue &&
                    watch.ShouldNotifyPrice(variant.CurrentPrice.Value))
                {
                    triggers.Add(new WatchTrigger(
                        watch.Id,
                        watch.UserId,
                        watch.ProductVariantId,
                        WatchTriggerType.Price,
                        variant.CurrentPrice));

                    generatedNotification = true;
                }

                if (watch.MonitorAvailability &&
                    watch.ShouldNotifyAvailability(variant.IsAvailable))
                {
                    triggers.Add(new WatchTrigger(
                        watch.Id,
                        watch.UserId,
                        watch.ProductVariantId,
                        WatchTriggerType.Availability,
                        variant.CurrentPrice));

                    generatedNotification = true;
                }
            }
            else
            {
                // Product-level watches have no associated variant.
                var currentPrice = watch.Product.CurrentPrice;

                if (watch.MonitorPrice &&
                    currentPrice.HasValue &&
                    watch.ShouldNotifyPrice(currentPrice.Value))
                {
                    triggers.Add(new WatchTrigger(
                        watch.Id,
                        watch.UserId,
                        null,
                        WatchTriggerType.Price,
                        currentPrice));

                    generatedNotification = true;
                }
            }

            if (generatedNotification)
            {
                // Stop future monitoring after the first successful trigger.
                watch.MarkTriggered();
            }

            watch.MarkChecked();
        }

        return triggers;
    }
}
