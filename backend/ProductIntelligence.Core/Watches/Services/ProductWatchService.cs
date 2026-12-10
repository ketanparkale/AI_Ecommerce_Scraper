using ProductIntelligence.Core.Common;
using ProductIntelligence.Core.Products.Entities;
using ProductIntelligence.Core.Products.Interfaces;
using ProductIntelligence.Core.Watches.DTOs;
using ProductIntelligence.Core.Watches.Entities;
using ProductIntelligence.Core.Notifications.Services;
namespace ProductIntelligence.Core.Watches.Services;

public class ProductWatchService
{
    private readonly IProductWatchRepository _watchRepository;
    private readonly IProductRepository _productRepository;
    private readonly IProductVariantRepository _variantRepository;
    private readonly IUnitOfWork _unitOfWork;

    private readonly WatchEvaluationService _watchEvaluationService;
    private readonly NotificationService _notificationService;

    public ProductWatchService(
        IProductWatchRepository watchRepository,
        IProductRepository productRepository,
        IProductVariantRepository variantRepository,
        IUnitOfWork unitOfWork,
        WatchEvaluationService watchEvaluationService,
        NotificationService notificationService)
    {
        _watchRepository = watchRepository;
        _productRepository = productRepository;
        _variantRepository = variantRepository;
        _unitOfWork = unitOfWork;
        _watchEvaluationService = watchEvaluationService;
        _notificationService = notificationService;
    }

    public async Task<Guid> CreateWatchAsync(
        Guid userId,
        CreateProductWatchRequestDto request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        if (userId == Guid.Empty)
            throw new ArgumentException("Invalid user ID.", nameof(userId));

        if (string.IsNullOrWhiteSpace(request.ProductUrl))
            throw new ArgumentException("Product URL is required.");

        if (request.Product is null ||
            string.IsNullOrWhiteSpace(request.Product.Title))
        {
            throw new ArgumentException("Valid product information is required.");
        }

        if (!request.MonitorPrice && !request.MonitorAvailability)
            throw new ArgumentException("At least one monitoring condition is required.");

        if (request.MonitorPrice &&
            (!request.TargetPrice.HasValue || request.TargetPrice.Value <= 0))
        {
            throw new ArgumentException("A valid target price is required.");
        }

        if (!request.MonitorPrice && request.TargetPrice.HasValue)
            throw new ArgumentException(
                "Target price cannot be supplied when price monitoring is disabled.");

        if (!Uri.TryCreate(request.ProductUrl, UriKind.Absolute, out var uri) ||
            (uri.Scheme != Uri.UriSchemeHttp &&
             uri.Scheme != Uri.UriSchemeHttps))
        {
            throw new ArgumentException("Invalid product URL.");
        }

        var colors = request.Product.Colors ?? [];
        var hasSizes = colors.Any(c => c.Sizes is { Count: > 0 });

        // A product with no sizes supports product-level price monitoring only.
        if (!hasSizes)
        {
            if (!request.MonitorPrice || request.MonitorAvailability)
            {
                throw new ArgumentException(
                    "Products without sizes support price monitoring only.");
            }

            if (!string.IsNullOrWhiteSpace(request.Size))
            {
                throw new ArgumentException(
                    "A size cannot be selected because this product has no sizes.");
            }
        }
        else if (string.IsNullOrWhiteSpace(request.Size))
        {
            throw new ArgumentException(
                "This product has sizes. Please select a size to create the watch.");
        }

        // Resolve the selected variant only when the scraped product has sizes.
        ProductVariant? selectedVariant = null;

        if (hasSizes)
        {
            var matchingColors = colors
                .Where(c =>
                    !string.IsNullOrWhiteSpace(c.Color) &&
                    (string.IsNullOrWhiteSpace(request.Color) ||
                     string.Equals(
                         c.Color.Trim(),
                         request.Color.Trim(),
                         StringComparison.OrdinalIgnoreCase)))
                .ToList();

            if (matchingColors.Count == 0)
                throw new ArgumentException("Requested product color was not found.");

            var matchingVariants = matchingColors
                .SelectMany(color => (color.Sizes ?? [])
                    .Where(size =>
                        string.Equals(
                            size.Size?.Trim(),
                            request.Size!.Trim(),
                            StringComparison.OrdinalIgnoreCase))
                    .Select(size => new { Color = color, Size = size }))
                .ToList();

            if (matchingVariants.Count == 0)
                throw new ArgumentException("Requested product size was not found.");

            if (matchingVariants.Count > 1)
            {
                throw new ArgumentException(
                    "Multiple matching variants found. Specify the product color.");
            }

            var selected = matchingVariants[0];

            var productForVariant = await _productRepository.GetByUrlAsync(
                request.ProductUrl,
                cancellationToken);

            // The product is created below if it does not already exist.
            if (productForVariant is not null)
            {
                selectedVariant = await _variantRepository.GetByProductAndAttributesAsync(
                    productForVariant.Id,
                    selected.Color.Color,
                    selected.Size.Size,
                    cancellationToken);
            }
        }

        // Find or create the product.
        var product = await _productRepository.GetByUrlAsync(
            request.ProductUrl,
            cancellationToken);

        if (product is null)
        {
            product = new Product(
                productUrl: request.ProductUrl,
                platform: uri.Host,
                title: request.Product.Title,
                imageUrl: request.ImgUrl ?? request.Product.ImageUrl);

            await _productRepository.AddAsync(product, cancellationToken);
        }
        else
        {
            product.UpdateDetails(
                request.Product.Title,
                request.ImgUrl ?? request.Product.ImageUrl);
        }

        // Keep the product-level price current when the scraper supplied it.
        // This is independent of whether the product has size variants.
        if (request.Product.CurrentPrice.HasValue)
            product.UpdatePriceObservation(request.Product.CurrentPrice);

        if (hasSizes)
        {
            var selected = colors
                .Where(c =>
                    !string.IsNullOrWhiteSpace(c.Color) &&
                    (string.IsNullOrWhiteSpace(request.Color) ||
                     string.Equals(
                         c.Color.Trim(),
                         request.Color.Trim(),
                         StringComparison.OrdinalIgnoreCase)))
                .SelectMany(color => (color.Sizes ?? [])
                    .Where(size =>
                        string.Equals(
                            size.Size?.Trim(),
                            request.Size!.Trim(),
                            StringComparison.OrdinalIgnoreCase))
                    .Select(size => new { Color = color, Size = size }))
                .Single();

            selectedVariant ??= await _variantRepository.GetByProductAndAttributesAsync(
                product.Id,
                selected.Color.Color,
                selected.Size.Size,
                cancellationToken);

            if (selectedVariant is null)
            {
                selectedVariant = new ProductVariant(
                    productId: product.Id,
                    color: selected.Color.Color,
                    size: selected.Size.Size,
                    price: selected.Size.Price,
                    isAvailable: selected.Size.Available,
                    colorExternalId: selected.Color.Pid,
                    sizeExternalId: selected.Size.Pid);

                await _variantRepository.AddAsync(
                    selectedVariant,
                    cancellationToken);
            }
            else
            {
                selectedVariant.UpdateObservation(
                    selected.Size.Price,
                    selected.Size.Available,
                    selected.Color.Pid,
                    selected.Size.Pid);
            }
        }

        // A null variant ID means this is a product-level price watch.
        // Create the watch.
        var watch = new ProductWatch(
            userId: userId,
            productId: product.Id,
            productVariantId: selectedVariant?.Id,
            targetPrice: request.TargetPrice,
            monitorPrice: request.MonitorPrice,
            monitorAvailability: request.MonitorAvailability);

        await _watchRepository.AddAsync(watch, cancellationToken);

        // First save: persist the product, variant and watch.
        // The evaluation query must be able to retrieve the new watch.
        await _unitOfWork.SaveChangesAsync(cancellationToken);

        // Evaluate the newly created watch using the initial scraped observation.
        var triggers = await _watchEvaluationService.EvaluateProductAsync(
            product.Id,
            cancellationToken);

        // Create notifications for conditions already satisfied.
        await _notificationService.CreateNotificationsAsync(
            triggers,
            cancellationToken);

        // Second save: persist notification records and watch evaluation state.
        await _unitOfWork.SaveChangesAsync(cancellationToken);

        return watch.Id;
    }

    public async Task<List<ProductWatchResponseDto>> GetUserWatchesAsync(
        Guid userId,
        CancellationToken cancellationToken = default)
    {
        var watches = await _watchRepository.GetByUserIdAsync(
            userId,
            cancellationToken);

        return watches.Select(watch => new ProductWatchResponseDto
        {
            Id = watch.Id,
            ProductId = watch.ProductId,
            ProductVariantId = watch.ProductVariantId,
            ProductName = watch.Product.Title,
            ProductImageUrl = watch.Product.ImageUrl,
            Color = watch.ProductVariant?.Color ?? string.Empty,
            Size = watch.ProductVariant?.Size ?? string.Empty,
            TargetPrice = watch.TargetPrice,
            CurrentPrice = watch.ProductVariant?.CurrentPrice
                           ?? watch.Product.CurrentPrice,
            MonitorPrice = watch.MonitorPrice,
            MonitorAvailability = watch.MonitorAvailability,
            IsActive = watch.IsActive,
            CreatedAtUtc = watch.CreatedAtUtc,
            LastCheckedAtUtc = watch.LastCheckedAtUtc,
            LastNotifiedAtUtc = watch.LastNotifiedAtUtc
        }).ToList();
    }

    public async Task<bool> PauseWatchAsync(
        Guid watchId,
        Guid userId,
        CancellationToken cancellationToken = default)
    {
        var watch = await _watchRepository.GetByIdForUserAsync(
            watchId, userId, cancellationToken);

        if (watch is null)
            return false;

        watch.Pause();
        await _unitOfWork.SaveChangesAsync(cancellationToken);
        return true;
    }

    public async Task<bool> ResumeWatchAsync(
        Guid watchId,
        Guid userId,
        CancellationToken cancellationToken = default)
    {
        var watch = await _watchRepository.GetByIdForUserAsync(
            watchId, userId, cancellationToken);

        if (watch is null)
            return false;

        watch.Resume();
        await _unitOfWork.SaveChangesAsync(cancellationToken);
        return true;
    }

    public async Task<bool> DeleteWatchAsync(
        Guid watchId,
        Guid userId,
        CancellationToken cancellationToken = default)
    {
        var watch = await _watchRepository.GetByIdForUserAsync(
            watchId, userId, cancellationToken);

        if (watch is null)
            return false;

        _watchRepository.Delete(watch);
        await _unitOfWork.SaveChangesAsync(cancellationToken);
        return true;
    }
}