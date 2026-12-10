
import type { AppNotification } from "../../services/notificationService";
import "./NotificationPanel.css";

interface NotificationPanelProps {
  notifications: AppNotification[];
  loading: boolean;
  error: string;
  updatingNotificationId: string | null;
  deletingNotificationId: string | null;
  onRetry: () => void;
  onMarkAsRead: (notification: AppNotification) => void;
  onDelete: (notification: AppNotification) => void;
}

function getRelativeTime(dateString: string): string {
  const date = new Date(dateString);

  if (!Number.isFinite(date.getTime())) {
    return "Unknown time";
  }

  const difference = Date.now() - date.getTime();

  if (difference < 0) return "Just now";

  const minutes = Math.floor(difference / 60_000);

  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes}m ago`;

  const hours = Math.floor(minutes / 60);

  if (hours < 24) return `${hours}h ago`;

  const days = Math.floor(hours / 24);

  if (days < 7) return `${days}d ago`;

  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });
}

function getNotificationIcon(type: AppNotification["type"]) {
  if (type === 1) {
    return (
      <span className="notification-icon price" aria-hidden="true">
        ₹
      </span>
    );
  }

  return (
    <span className="notification-icon availability" aria-hidden="true">
      ✓
    </span>
  );
}

function getCurrentPrice(message: string): string {
  const match = message.match(/₹\s?[\d,]+(?:\.\d{1,2})?/);
  return match?.[0] ?? "";
}

export default function NotificationPanel({
  notifications,
  loading,
  error,
  updatingNotificationId,
  deletingNotificationId,
  onRetry,
  onMarkAsRead,
  onDelete,
}: NotificationPanelProps) {
  const unreadCount = notifications.filter(
    (notification) => !notification.isRead
  ).length;

  return (
    <div className="overview-card notifications-card">
      <div className="overview-card-header">
        <div>
          <h2>Notifications</h2>
          <p>
            {unreadCount > 0
              ? `${unreadCount} unread notification${
                  unreadCount === 1 ? "" : "s"
                }`
              : "Your latest product updates"}
          </p>
        </div>

        <div className="notification-bell-wrapper">
          <span className="notification-bell" aria-hidden="true">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
              <path d="M10 21h4" />
            </svg>
          </span>

          {unreadCount > 0 && (
            <span className="notification-count-badge">
              {unreadCount > 99 ? "99+" : unreadCount}
            </span>
          )}
        </div>
      </div>

      <div className="notifications-content">
        {loading ? (
          <div className="notifications-empty">
            Loading notifications...
          </div>
        ) : error ? (
          <div className="notifications-empty notification-error-text">
            <span>{error}</span>
            <button
              className="notification-retry-button"
              onClick={onRetry}
              type="button"
            >
              Retry
            </button>
          </div>
        ) : notifications.length === 0 ? (
          <div className="notifications-empty">
            You're all caught up. No notifications yet.
          </div>
        ) : (
          notifications.slice(0, 4).map((notification) => {
            const isUpdating =
              updatingNotificationId === notification.id;

            const isDeleting =
              deletingNotificationId === notification.id;

            return (
              <article
                className={`notification-item ${
                  notification.isRead ? "" : "unread"
                }`}
                key={notification.id}
              >
                {getNotificationIcon(notification.type)}

                <div className="notification-details">
                  <div className="notification-product">
                    {notification.productImageUrl && (
                      <img
                        className="notification-product-image"
                        src={notification.productImageUrl}
                        alt={notification.productTitle}
                      />
                    )}

                    <div className="notification-product-info">
                      <a
                        className="notification-product-title"
                        href={notification.productUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {notification.productTitle || "Product"}
                      </a>
                    </div>
                  </div>

                  <p className="notification-price-message">
                    <strong>Price target reached</strong>
                    {getCurrentPrice(notification.message) && (
                      <> : {getCurrentPrice(notification.message)}</>
                    )}
                  </p>
                </div>

                <button
                  className="notification-delete-button"
                  type="button"
                  disabled={isDeleting || isUpdating}
                  onClick={() => onDelete(notification)}
                  aria-label={`Delete notification: ${notification.productTitle}`}
                  title="Delete notification"
                >
                  {isDeleting ? (
                    <span className="notification-delete-spinner" aria-label="Deleting..." />
                  ) : (
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M3 6h18" />
                      <path d="M8 6V4h8v2" />
                      <path d="m19 6-1 14H6L5 6" />
                      <path d="M10 11v5" />
                      <path d="M14 11v5" />
                    </svg>
                  )}
                </button>
              </article>
            );
          })
        )}
      </div>
    </div>
  );
}
