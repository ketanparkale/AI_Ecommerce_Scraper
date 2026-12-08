
import {
  getAccessToken,
  refreshAccessToken,
  clearAccessToken,
} from "./authService";

let refreshPromise: Promise<string> | null = null;

function getNewAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = refreshAccessToken().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

function notifySessionExpired(): void {
  clearAccessToken();
  window.dispatchEvent(new Event("auth:session-expired"));
}

function isAuthenticationEndpoint(url: string): boolean {
  try {
    const parsedUrl = new URL(url, window.location.origin);
    return parsedUrl.pathname.startsWith("/api/auth/");
  } catch {
    return false;
  }
}

function createHeaders(
  options: RequestInit,
  token: string | null
): Headers {
  const headers = new Headers(options.headers);

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.delete("Authorization");
  }

  return headers;
}


export async function apiRequest(
  url: string,
  options: RequestInit = {}
): Promise<Response> {
  const originalToken = getAccessToken();

  console.log("[apiClient] Sending request:", url);

  const makeRequest = (token: string | null): Promise<Response> => {
    return fetch(url, {
      ...options,
      headers: createHeaders(options, token),
      credentials: options.credentials ?? "same-origin",
    });
  };

  const response = await makeRequest(originalToken);

  console.log("[apiClient] Response status:", response.status);

  if (response.status !== 401 || isAuthenticationEndpoint(url)) {
    return response;
  }

  console.log("[apiClient] 401 detected. Attempting token refresh...");

  try {
    const latestToken = getAccessToken();

    const newToken =
      latestToken && latestToken !== originalToken
        ? latestToken
        : await getNewAccessToken();

    console.log("[apiClient] Token refreshed. Retrying request...");

    const retryResponse = await makeRequest(newToken);

    console.log("[apiClient] Retry status:", retryResponse.status);

    if (retryResponse.status === 401) {
      notifySessionExpired();
    }

    return retryResponse;
  } catch (error) {
    console.error("[apiClient] Token refresh failed:", error);
    notifySessionExpired();
    return response;
  }
}

