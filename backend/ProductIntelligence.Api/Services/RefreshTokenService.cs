
using System.Data;
using System.Security.Cryptography;
using System.Text;

using Microsoft.AspNetCore.WebUtilities;
using Microsoft.EntityFrameworkCore;

using ProductIntelligence.Infrastructure.Data;
using ProductIntelligence.Infrastructure.Identity;

namespace ProductIntelligence.Api.Services;

public sealed record RefreshTokenResult(
    Guid UserId,
    string RawToken,
    DateTime ExpiresAtUtc
);

public class RefreshTokenService
{
    private const int TokenByteLength = 64;

    private readonly ApplicationDbContext _dbContext;
    private readonly IConfiguration _configuration;

    public RefreshTokenService(
        ApplicationDbContext dbContext,
        IConfiguration configuration)
    {
        _dbContext = dbContext;
        _configuration = configuration;
    }

    public async Task<RefreshTokenResult> CreateAsync(
        Guid userId,
        CancellationToken cancellationToken = default)
    {
        var rawToken = GenerateRawToken();
        var tokenHash = HashToken(rawToken);
        var expiresAtUtc = GetExpiryDate();

        var refreshToken = new RefreshToken(
            userId,
            tokenHash,
            expiresAtUtc);

        _dbContext.RefreshTokens.Add(refreshToken);

        await _dbContext.SaveChangesAsync(cancellationToken);

        return new RefreshTokenResult(
            userId,
            rawToken,
            expiresAtUtc);
    }

    public async Task<RefreshTokenResult?> RotateAsync(
        string rawToken,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(rawToken))
            return null;

        var existingHash = HashToken(rawToken);

        // Serializable isolation prevents two concurrent requests
        // from successfully rotating the same refresh token.
        await using var transaction =
            await _dbContext.Database.BeginTransactionAsync(
                IsolationLevel.Serializable,
                cancellationToken);

        var existingToken = await _dbContext.RefreshTokens
            .SingleOrDefaultAsync(
                token => token.TokenHash == existingHash,
                cancellationToken);

        if (existingToken is null || !existingToken.IsActive)
            return null;

        var replacementRawToken = GenerateRawToken();
        var replacementHash = HashToken(replacementRawToken);
        var replacementExpiry = GetExpiryDate();

        existingToken.Revoke(replacementHash);

        var replacementToken = new RefreshToken(
            existingToken.UserId,
            replacementHash,
            replacementExpiry);

        _dbContext.RefreshTokens.Add(replacementToken);

        await _dbContext.SaveChangesAsync(cancellationToken);

        await transaction.CommitAsync(cancellationToken);

        return new RefreshTokenResult(
            existingToken.UserId,
            replacementRawToken,
            replacementExpiry);
    }

    public async Task<bool> RevokeAsync(
        string rawToken,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(rawToken))
            return false;

        var tokenHash = HashToken(rawToken);

        var refreshToken = await _dbContext.RefreshTokens
            .SingleOrDefaultAsync(
                token => token.TokenHash == tokenHash,
                cancellationToken);

        if (refreshToken is null || refreshToken.IsRevoked)
            return false;

        refreshToken.Revoke();

        await _dbContext.SaveChangesAsync(cancellationToken);

        return true;
    }

    private string GenerateRawToken()
    {
        var randomBytes = RandomNumberGenerator.GetBytes(TokenByteLength);

        return WebEncoders.Base64UrlEncode(randomBytes);
    }

    private static string HashToken(string rawToken)
    {
        var bytes = Encoding.UTF8.GetBytes(rawToken);
        var hash = SHA256.HashData(bytes);

        return Convert.ToHexString(hash);
    }

    private DateTime GetExpiryDate()
    {
        var expiryDays = _configuration.GetValue<int?>(
            "RefreshToken:ExpiryDays") ?? 14;

        if (expiryDays <= 0)
        {
            throw new InvalidOperationException(
                "Refresh token expiry must be greater than zero.");
        }

        return DateTime.UtcNow.AddDays(expiryDays);
    }
}
