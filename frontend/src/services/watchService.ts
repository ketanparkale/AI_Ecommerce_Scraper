
import { apiRequest } from "./apiClient";

const API_URL =
  import.meta.env.VITE_API_URL || "http://localhost:5284";

export interface ProductWatch {
  id: string;
  productVariantId: string;
  productName?: string | null;
  productImageUrl?: string | null;
  productUrl?: string | null;
  color: string | null;
  size: string | null;
  targetPrice: number | null;
  currentPrice?: number | null;
  monitorPrice: boolean;
  monitorAvailability: boolean;
  isActive: boolean;
  createdAtUtc: string;
  lastCheckedAtUtc: string | null;
  lastNotifiedAtUtc: string | null;
}

async function request<T>(
  endpoint: string,
  _accessToken?: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await apiRequest(
    `${API_URL}/api/ProductWatches${endpoint}`,
    options
  );

  if (!response.ok) {
    const responseBody = await response.text();

    throw new Error(
      `Watch API request failed (${response.status}): ${
        responseBody || response.statusText
      }`
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export function getWatches(
  accessToken?: string
): Promise<ProductWatch[]> {
  return request<ProductWatch[]>("", accessToken);
}

export function pauseWatch(
  id: string,
  accessToken?: string
): Promise<void> {
  return request<void>(
    `/${encodeURIComponent(id)}/pause`,
    accessToken,
    { method: "PATCH" }
  );
}

export function resumeWatch(
  id: string,
  accessToken?: string
): Promise<void> {
  return request<void>(
    `/${encodeURIComponent(id)}/resume`,
    accessToken,
    { method: "PATCH" }
  );
}

export function deleteWatch(
  id: string,
  accessToken?: string
): Promise<void> {
  return request<void>(
    `/${encodeURIComponent(id)}`,
    accessToken,
    { method: "DELETE" }
  );
}
