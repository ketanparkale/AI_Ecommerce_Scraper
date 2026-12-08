
using Microsoft.Extensions.Logging;
using ProductIntelligence.Core.Common;
using ProductIntelligence.Core.Products.DTOs;
using ProductIntelligence.Core.Products.Entities;
using ProductIntelligence.Core.Products.Interfaces;
using ProductIntelligence.Core.Watches.Services;
using ProductIntelligence.Core.Notifications.Services;

namespace ProductIntelligence.Core.Products.Services;

public class ProductMonitoringService
{
    private readonly IProductPriceHistoryRepository _priceHistoryRepository;
    private readonly IProductRepository _productRepository;
    private readonly IProductWatchRepository _watchRepository;
    private readonly IProductScraperClient _scraperClient;
    private readonly IUnitOfWork _unitOfWork;
    private readonly WatchEvaluationService _watchEvaluationService;
    private readonly NotificationService _notificationService;
    private readonly ILogger<ProductMonitoringService> _logger;

    public ProductMonitoringService(
        IProductRepository productRepository,
        IProductScraperClient scraperClient,
        IProductPriceHistoryRepository priceHistoryRepository,
        IProductWatchRepository watchRepository,
        IUnitOfWork unitOfWork,
        WatchEvaluationService watchEvaluationService,
        NotificationService notificationService,
        ILogger<ProductMonitoringService> logger)
    {
        _productRepository = productRepository;
        _scraperClient = scraperClient;
        _priceHistoryRepository = priceHistoryRepository;
        _watchRepository = watchRepository;
        _unitOfWork = unitOfWork;
        _watchEvaluationService = watchEvaluationService;
        _notificationService = notificationService;
        _logger = logger;
    }

    public async Task<int> ProcessScrapedProductAsync(
        Guid productId,
        ScrapedProductDto scrapedProduct,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(scrapedProduct);

        var activeWatches = await _watchRepository.GetActiveByProductIdAsync(
            productId,
            cancellationToken);

        return await ProcessScrapedProductAsync(
            productId,
            scrapedProduct,
            activeWatches,
            cancellationToken);
    }

    private async Task<int> ProcessScrapedProductAsync(
        Guid productId,
        ScrapedProductDto scrapedProduct,
        IReadOnlyCollection<ProductIntelligence.Core.Watches.Entities.ProductWatch> activeWatches,
        CancellationToken cancellationToken)
    {
        if (activeWatches.Count == 0)
        {
            _logger.LogInformation(
                "No active watches found for product {ProductId}.",
                productId);

            return 0;
        }

        var watchedVariants = activeWatches
            .Where(watch => watch.ProductVariant is not null)
            .Select(watch => watch.ProductVariant!)
            .GroupBy(variant => CreateVariantKey(variant.Color, variant.Size))
            .Select(group => group.First())
            .ToDictionary(
                variant => CreateVariantKey(variant.Color, variant.Size));

        var historyRecords = new List<ProductPriceHistory>();
        var processedVariants = 0;

        foreach (var color in scrapedProduct.Colors)
        {
            foreach (var size in color.Sizes)
            {
                var key = CreateVariantKey(color.Color, size.Size);

                if (!watchedVariants.TryGetValue(key, out var watchedVariant))
                {
                    continue;
                }

                var changed = watchedVariant.UpdateObservation(
                    size.Price,
                    size.Available,
                    color.Pid,
                    size.Pid);

                if (changed)
                {
                    historyRecords.Add(
                        new ProductPriceHistory(
                            watchedVariant.Id,
                            watchedVariant.CurrentPrice,
                            watchedVariant.IsAvailable));
                }

                processedVariants++;

                _logger.LogDebug(
                    "Updated watched variant {VariantId}: {Color} / {Size}.",
                    watchedVariant.Id,
                    watchedVariant.Color,
                    watchedVariant.Size);
            }
        }

        await _priceHistoryRepository.AddRangeAsync(
            historyRecords,
            cancellationToken);

        _logger.LogInformation(
            "Processed {ProcessedCount} watched variants out of {WatchedCount} distinct watched variants for product {ProductId}.",
            processedVariants,
            watchedVariants.Count,
            productId);

        return processedVariants;
    }

    public async Task<int> RefreshProductAsync(
        Guid productId,
        CancellationToken cancellationToken = default)
    {
        var product = await _productRepository.GetByIdAsync(
            productId,
            cancellationToken);

        if (product is null)
        {
            throw new KeyNotFoundException(
                $"Product with ID '{productId}' was not found.");
        }

        var activeWatches = await _watchRepository.GetActiveByProductIdAsync(
            productId,
            cancellationToken);

        if (activeWatches.Count == 0)
        {
            _logger.LogInformation(
                "Skipping product {ProductId}: no active watches.",
                productId);

            return 0;
        }

        // Only variant-specific watches need size PIDs.
        // Product-level price watches do not require a variant.
        var watchedVariantPids = activeWatches
            .Where(watch => watch.ProductVariant is not null)
            .Select(watch => watch.ProductVariant!.SizeExternalId)
            .OfType<string>()
            .Where(pid => !string.IsNullOrWhiteSpace(pid))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        _logger.LogInformation(
            "Refreshing product {ProductId}. Active watches: {WatchCount}, variant PIDs: {PidCount}.",
            productId,
            activeWatches.Count,
            watchedVariantPids.Count);

        // An empty PID list is valid: we still need the main product price.
        var scrapedProduct = await _scraperClient.ScrapeProductAsync(
            product.ProductUrl,
            cancellationToken,
            watchedVariantPids);

        ArgumentNullException.ThrowIfNull(scrapedProduct);

        // Update product-level information independently of variants.
        product.UpdateDetails(
            scrapedProduct.Title,
            scrapedProduct.ImageUrl);

        product.UpdatePriceObservation(
            scrapedProduct.CurrentPrice);

        // Check which requested variant PIDs the scraper returned.
        var returnedPids = scrapedProduct.Colors
            .SelectMany(color => color.Sizes)
            .Select(size => size.Pid)
            .OfType<string>()
            .Where(pid => !string.IsNullOrWhiteSpace(pid))
            .ToHashSet(StringComparer.OrdinalIgnoreCase);

        var missingPids = watchedVariantPids
            .Where(pid => !returnedPids.Contains(pid))
            .ToList();

        if (missingPids.Count > 0)
        {
            _logger.LogWarning(
                "Scraper did not return {MissingCount} watched variant PIDs for product {ProductId}: {MissingPids}. Continuing with available product and variant data.",
                missingPids.Count,
                productId,
                string.Join(", ", missingPids));
        }

        // Process whichever watched variants were returned.
        // Product-level watches are handled separately through Product.CurrentPrice.
        var processedVariants = await ProcessScrapedProductAsync(
            productId,
            scrapedProduct,
            activeWatches,
            cancellationToken);

        // Evaluate both product-level and variant-level watches.
        var triggers = await _watchEvaluationService.EvaluateProductAsync(
            productId,
            cancellationToken);

        var notificationsCreated =
            await _notificationService.CreateNotificationsAsync(
                triggers,
                cancellationToken);

        await _unitOfWork.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Product {ProductId} refreshed. Watched variants processed: {VariantCount}. Notifications created: {NotificationCount}.",
            productId,
            processedVariants,
            notificationsCreated);

        return processedVariants;
    }
    private static string CreateVariantKey(string color, string size)
    {
        return $"{color.Trim().ToUpperInvariant()}|{size.Trim().ToUpperInvariant()}";
    }
}
