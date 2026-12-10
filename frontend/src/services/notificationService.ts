
export type NotificationType = 1 | 2;

export interface AppNotification {
  id: string;
  type: NotificationType;
  title: string;
  message: string;
  isRead: boolean;
  createdAtUtc: string;

  // Product information
  productId: string;
  productTitle: string;
  productImageUrl: string | null;
  productUrl: string;

  // Optional variant information
  productVariantId: string | null;
  size: string | null;
  color: string | null;
}

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:5284";

export async function getNotifications(
  accessToken: string
): Promise<AppNotification[]> {
  const response = await fetch(`${API_BASE_URL}/api/Notifications`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Unable to load notifications.");
  }

  return response.json();
}

export async function markNotificationAsRead(
  notificationId: string,
  accessToken: string
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/Notifications/${notificationId}/read`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: "application/json",
      },
    }
  );

  if (!response.ok) {
    throw new Error("Unable to mark notification as read.");
  }
}

export async function deleteNotification(
  notificationId: string,
  accessToken: string
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/Notifications/${notificationId}`,
    {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: "application/json",
      },
    }
  );

  if (!response.ok) {
    throw new Error("Unable to delete notification.");
  }
}
