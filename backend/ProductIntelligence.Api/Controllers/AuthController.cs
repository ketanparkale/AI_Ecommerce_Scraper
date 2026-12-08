
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;

using ProductIntelligence.Api.Contracts.Auth;
using ProductIntelligence.Api.Services;
using ProductIntelligence.Infrastructure.Identity;

namespace ProductIntelligence.Api.Controllers;

[ApiController]
[Route("api/[controller]")]
public class AuthController : ControllerBase
{
    private const string RefreshTokenCookieName = "refreshToken";

    private readonly UserManager<ApplicationUser> _userManager;
    private readonly SignInManager<ApplicationUser> _signInManager;
    private readonly JwtTokenService _jwtTokenService;
    private readonly RefreshTokenService _refreshTokenService;

    public AuthController(
        UserManager<ApplicationUser> userManager,
        SignInManager<ApplicationUser> signInManager,
        JwtTokenService jwtTokenService,
        RefreshTokenService refreshTokenService)
    {
        _userManager = userManager;
        _signInManager = signInManager;
        _jwtTokenService = jwtTokenService;
        _refreshTokenService = refreshTokenService;
    }

    [AllowAnonymous]
    [HttpPost("register")]
    public async Task<IActionResult> Register(
        RegisterRequest request,
        CancellationToken cancellationToken)
    {
        var existingUser = await _userManager.FindByEmailAsync(request.Email);

        if (existingUser is not null)
        {
            return Conflict(new
            {
                message = "Email is already registered."
            });
        }

        var user = new ApplicationUser
        {
            UserName = request.Email,
            Email = request.Email,
            FullName = request.FullName
        };

        var result = await _userManager.CreateAsync(user, request.Password);

        if (!result.Succeeded)
        {
            return BadRequest(new
            {
                errors = result.Errors.Select(error => error.Description)
            });
        }

        return await CreateAuthenticationResponseAsync(
            user,
            cancellationToken);
    }

    [AllowAnonymous]
    [HttpPost("login")]
    public async Task<IActionResult> Login(
        LoginRequest request,
        CancellationToken cancellationToken)
    {
        var user = await _userManager.FindByEmailAsync(request.Email);

        if (user is null)
        {
            return Unauthorized(new
            {
                message = "Invalid email or password."
            });
        }

        var result = await _signInManager.CheckPasswordSignInAsync(
            user,
            request.Password,
            lockoutOnFailure: true);

        if (result.IsLockedOut)
        {
            return Unauthorized(new
            {
                message = "Account temporarily locked. Try again later."
            });
        }

        if (!result.Succeeded)
        {
            return Unauthorized(new
            {
                message = "Invalid email or password."
            });
        }

        return await CreateAuthenticationResponseAsync(
            user,
            cancellationToken);
    }

    [AllowAnonymous]
    [HttpPost("refresh")]
    public async Task<IActionResult> Refresh(
        CancellationToken cancellationToken)
    {
        if (!Request.Cookies.TryGetValue(
                RefreshTokenCookieName,
                out var rawRefreshToken) ||
            string.IsNullOrWhiteSpace(rawRefreshToken))
        {
            ClearRefreshTokenCookie();

            return Unauthorized(new
            {
                message = "Refresh token is missing."
            });
        }

        var rotatedToken = await _refreshTokenService.RotateAsync(
            rawRefreshToken,
            cancellationToken);

        if (rotatedToken is null)
        {
            ClearRefreshTokenCookie();

            return Unauthorized(new
            {
                message = "Refresh token is invalid or expired. Please log in again."
            });
        }

        var user = await _userManager.FindByIdAsync(
            rotatedToken.UserId.ToString());

        if (user is null)
        {
            await _refreshTokenService.RevokeAsync(
                rotatedToken.RawToken,
                cancellationToken);

            ClearRefreshTokenCookie();

            return Unauthorized(new
            {
                message = "User account no longer exists."
            });
        }

        var accessToken = _jwtTokenService.GenerateToken(user);

        SetRefreshTokenCookie(
            rotatedToken.RawToken,
            rotatedToken.ExpiresAtUtc);

        SetNoCacheHeaders();

        return Ok(new AuthResponse
        {
            Token = accessToken,
            UserId = user.Id,
            Email = user.Email ?? string.Empty,
            FullName = user.FullName ?? string.Empty
        });
    }

    [AllowAnonymous]
    [HttpPost("logout")]
    public async Task<IActionResult> Logout(
        CancellationToken cancellationToken)
    {
        if (Request.Cookies.TryGetValue(
                RefreshTokenCookieName,
                out var rawRefreshToken) &&
            !string.IsNullOrWhiteSpace(rawRefreshToken))
        {
            await _refreshTokenService.RevokeAsync(
                rawRefreshToken,
                cancellationToken);
        }

        ClearRefreshTokenCookie();

        return Ok(new
        {
            message = "Logged out successfully."
        });
    }

    private async Task<IActionResult> CreateAuthenticationResponseAsync(
        ApplicationUser user,
        CancellationToken cancellationToken)
    {
        var accessToken = _jwtTokenService.GenerateToken(user);

        var refreshToken = await _refreshTokenService.CreateAsync(
            user.Id,
            cancellationToken);

        SetRefreshTokenCookie(
            refreshToken.RawToken,
            refreshToken.ExpiresAtUtc);

        SetNoCacheHeaders();

        return Ok(new AuthResponse
        {
            Token = accessToken,
            UserId = user.Id,
            Email = user.Email!,
            FullName = user.FullName ?? string.Empty
        });
    }

    private void SetRefreshTokenCookie(
        string rawToken,
        DateTime expiresAtUtc)
    {
        var cookieOptions = new CookieOptions
        {
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.None,
            Expires = new DateTimeOffset(
                DateTime.SpecifyKind(expiresAtUtc, DateTimeKind.Utc)),
            Path = "/api/auth",
            IsEssential = true
        };

        Response.Cookies.Append(
            RefreshTokenCookieName,
            rawToken,
            cookieOptions);
    }

    private void ClearRefreshTokenCookie()
    {
        Response.Cookies.Delete(
            RefreshTokenCookieName,
            new CookieOptions
            {
                HttpOnly = true,
                Secure = true,
                SameSite = SameSiteMode.None,
                Path = "/api/auth",
                IsEssential = true
            });
    }

    private void SetNoCacheHeaders()
    {
        Response.Headers.CacheControl = "no-store";
        Response.Headers.Pragma = "no-cache";
    }
}
