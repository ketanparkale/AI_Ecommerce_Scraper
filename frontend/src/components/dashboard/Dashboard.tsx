
import { useCallback, useEffect, useRef, useState } from "react";
import ChatDrawer from "../chat/ChatDrawer";
import NotificationPanel from "../notifications/NotificationPanel";
import type { AuthenticatedUser } from "../../services/authService";
import {
  deleteWatch,
  getWatches,
  pauseWatch,
  resumeWatch,
  type ProductWatch,
} from "../../services/watchService";
import {
  getNotifications,
  markNotificationAsRead,
  deleteNotification,
  type AppNotification,
} from "../../services/notificationService";

import "./Dashboard.css";

interface DashboardProps {
  accessToken: string;
  currentUser: AuthenticatedUser;
  onLogout: () => void;
}

const POLLING_INTERVAL = 30_000;

function formatPrice(price: number | null | undefined): string {
  if (price == null) return "—";
  return `₹${price.toLocaleString("en-IN")}`;
}

function getCondition(watch: ProductWatch): string {
  const conditions: string[] = [];

  if (watch.monitorPrice) {
    conditions.push(
      watch.targetPrice != null
        ? `Price below ${formatPrice(watch.targetPrice)}`
        : "Price monitoring"
    );
  }

  if (watch.monitorAvailability) {
    const variant = [
      watch.size ? `Size ${watch.size}` : null,
      watch.color || null,
    ]
      .filter(Boolean)
      .join(" · ");

    conditions.push(
      variant ? `Availability: ${variant}` : "Availability monitoring"
    );
  }

  return conditions.join(" and ") || "No condition specified";
}

export default function Dashboard({
  accessToken,
  currentUser,
  onLogout,
}: DashboardProps) {
  const pollingInProgress = useRef(false);
  const refreshRequested = useRef(false);

  const [chatOpen, setChatOpen] = useState(false);
  const [watches, setWatches] = useState<ProductWatch[]>([]);
  const [activeNav, setActiveNav] = useState("Dashboard");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [processingWatchId, setProcessingWatchId] =
    useState<string | null>(null);

  // Notification state
  const [notifications, setNotifications] = useState<AppNotification[]>([]);
  const [notificationsLoading, setNotificationsLoading] = useState(true);
  const [notificationError, setNotificationError] = useState("");
  const [updatingNotificationId, setUpdatingNotificationId] =
    useState<string | null>(null);
  const [deletingNotificationId, setDeletingNotificationId] =
  useState<string | null>(null);

  // Load watches. If another refresh is requested during an active
  // request, queue one additional fetch instead of dropping it.
  const loadWatches = useCallback(
    async (showLoading = false): Promise<void> => {
      if (!accessToken) {
        setLoading(false);
        return;
      }

      if (pollingInProgress.current) {
        refreshRequested.current = true;
        return;
      }

      pollingInProgress.current = true;

      if (showLoading) {
        setLoading(true);
      }

      try {
        do {
          refreshRequested.current = false;

          const data = await getWatches(accessToken);
          setWatches(data);
          setError("");
        } while (refreshRequested.current);
      } catch (err) {
        console.error("Failed to load watches:", err);
        setError("Unable to load your watches. Please try again.");
      } finally {
        pollingInProgress.current = false;

        if (showLoading) {
          setLoading(false);
        }
      }
    },
    [accessToken]
  );

  // Fetch notifications from the backend.
  const loadNotifications = useCallback(async (): Promise<void> => {
    if (!accessToken) {
      setNotificationsLoading(false);
      return;
    }

    try {
      const data = await getNotifications(accessToken);
      setNotifications(data);
      setNotificationError("");
    } catch (err) {
      console.error("Failed to load notifications:", err);
      setNotificationError("Unable to load notifications.");
    } finally {
      setNotificationsLoading(false);
    }
  }, [accessToken]);

  // Initial watch load and periodic refresh.
  useEffect(() => {
    if (!accessToken) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    const poll = async (showLoading = false): Promise<void> => {
      if (cancelled) return;

      await loadWatches(showLoading);

      if (!cancelled) {
        timeoutId = setTimeout(() => {
          void poll(false);
        }, POLLING_INTERVAL);
      }
    };

    void poll(true);

    return () => {
      cancelled = true;

      if (timeoutId !== undefined) {
        clearTimeout(timeoutId);
      }
    };
  }, [accessToken, loadWatches]);

  // Initial notification load and periodic refresh.
  useEffect(() => {
    if (!accessToken) {
      setNotificationsLoading(false);
      return;
    }

    void loadNotifications();

    const intervalId = setInterval(() => {
      void loadNotifications();
    }, POLLING_INTERVAL);

    return () => clearInterval(intervalId);
  }, [accessToken, loadNotifications]);

  // Pause or resume a watch.
  const handleToggleWatch = async (watch: ProductWatch) => {
    setProcessingWatchId(watch.id);
    setActionError("");

    try {
      if (watch.isActive) {
        await pauseWatch(watch.id, accessToken);
      } else {
        await resumeWatch(watch.id, accessToken);
      }

      await loadWatches();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to update this watch."
      );
    } finally {
      setProcessingWatchId(null);
    }
  };

  // Delete a watch.
  const handleDeleteWatch = async (id: string) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this watch?"
    );

    if (!confirmed) return;

    setProcessingWatchId(id);
    setActionError("");

    try {
      await deleteWatch(id, accessToken);
      await loadWatches();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to delete this watch."
      );
    } finally {
      setProcessingWatchId(null);
    }
  };

  // Mark a notification as read.
  const handleMarkNotificationAsRead = async (
    notification: AppNotification
  ): Promise<void> => {
    if (notification.isRead || updatingNotificationId) return;

    setUpdatingNotificationId(notification.id);

    try {
      await markNotificationAsRead(notification.id, accessToken);

      setNotifications((current) =>
        current.map((item) =>
          item.id === notification.id
            ? { ...item, isRead: true }
            : item
        )
      );

      setNotificationError("");
    } catch (err) {
      console.error("Failed to update notification:", err);
      setNotificationError("Unable to update notification.");
    } finally {
      setUpdatingNotificationId(null);
    }
  };


  const handleDeleteNotification = async (
    notification: AppNotification
  ): Promise<void> => {
    if (deletingNotificationId !== null) {
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to delete this notification?"
    );

    if (!confirmed) {
      return;
    }

    setDeletingNotificationId(notification.id);
    setNotificationError("");

    try {
      await deleteNotification(notification.id, accessToken);

      // Update the UI only after the API confirms successful deletion.
      setNotifications((current) =>
        current.filter((item) => item.id !== notification.id)
      );
    } catch (error) {
      console.error("Failed to delete notification:", error);

      setNotificationError(
        "Unable to delete notification. Please try again."
      );
    } finally {
      setDeletingNotificationId(null);
    }
  };

  const activeCount = watches.filter((watch) => watch.isActive).length;
  const pausedCount = watches.length - activeCount;

  return (
    <div className="dashboard-layout">
      <main className="dashboard-main">
        <header className="topbar">
          <div className="topbar-left">
            <div className="brand">
              <div className="brand-icon">E</div>
              <span>
                Shop<span className="brand-highlight">Pilot</span>
              </span>
            </div>

            <div className="breadcrumb">
              Workspace / {activeNav}
            </div>
          </div>

          <div className="topbar-right">
            <div className="profile-actions">
              <button
                className={`profile-button ${
                  activeNav === "Profile" ? "selected" : ""
                }`}
                onClick={() => setActiveNav("Profile")}
                type="button"
              >
                <span aria-hidden="true">♙</span>
                Profile
              </button>

              <button
                className="logout-button"
                onClick={onLogout}
                type="button"
              >
                <span aria-hidden="true">↪</span>
                Logout
              </button>
            </div>

            <div className="profile-chip">
              <div className="profile-avatar">
                {(currentUser.fullName || "U").charAt(0).toUpperCase()}
              </div>

              <div className="profile-details">
                <strong>{currentUser.fullName || "User"}</strong>
                <span>{currentUser.email || "Account"}</span>
              </div>
            </div>
          </div>
        </header>

        <div className="dashboard-content">
          <section className="welcome-section">
            <div>
              <div className="welcome-eyebrow">
                YOUR SHOPPING COMMAND CENTER
              </div>

              <h1>
                Good to see you,{" "}
                {currentUser.fullName?.split(" ")[0] || "there"}! 👋
              </h1>

              <p>
                Track prices, discover products and make smarter shopping
                decisions.
              </p>
            </div>

            <button
              className="chat-cta"
              onClick={() => setChatOpen(true)}
              aria-label="Start a conversation with the AI shopping assistant"
              type="button"
            >
              <span className="chat-cta-icon" aria-hidden="true">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z" />
                  <path d="M8 12h.01M12 12h.01M16 12h.01" />
                </svg>
              </span>

              <span className="chat-cta-text">
                <strong>Start a Chat</strong>
                <small>Ask your AI shopping assistant</small>
              </span>

              <span className="chat-cta-arrow" aria-hidden="true">
                →
              </span>
            </button>
          </section>

          {/* Notifications and watch statistics */}
          <section className="dashboard-overview">
            <NotificationPanel
              notifications={notifications}
              loading={notificationsLoading}
              error={notificationError}
              updatingNotificationId={updatingNotificationId}
              deletingNotificationId={deletingNotificationId}
              onRetry={loadNotifications}
              onMarkAsRead={handleMarkNotificationAsRead}
              onDelete={handleDeleteNotification}
            />

            <div className="overview-card watch-statistics-card">
              <div className="overview-card-header">
                <div>
                  <h2>Watch Overview</h2>
                  <p>Your product monitoring summary</p>
                </div>
              </div>

              <div className="watch-statistics">
                <div className="watch-statistic">
                  <div className="watch-statistic-icon purple">
                    ◎
                  </div>
                  <span>Total Watches</span>
                  <strong>{loading ? "—" : watches.length}</strong>
                  <small>All tracked products</small>
                </div>

                <div className="watch-statistic">
                  <div className="watch-statistic-icon blue">
                    ✓
                  </div>
                  <span>Active Watches</span>
                  <strong>{loading ? "—" : activeCount}</strong>
                  <small>Currently monitoring</small>
                </div>

                <div className="watch-statistic">
                  <div className="watch-statistic-icon orange">
                    Ⅱ
                  </div>
                  <span>Paused Watches</span>
                  <strong>{loading ? "—" : pausedCount}</strong>
                  <small>Not currently monitoring</small>
                </div>
              </div>
            </div>
          </section>

          {/* Watches table */}
          <section className="watches-section">
            <div className="section-heading">
              <div>
                <h2>My Watches</h2>
                <p>Keep an eye on the products that matter to you.</p>
              </div>

              <button
                className="secondary-button"
                onClick={() => setChatOpen(true)}
                type="button"
              >
                + Create watch with AI
              </button>
            </div>

            {error && (
              <div className="watch-error">
                <p>{error}</p>
                <button
                  onClick={() => void loadWatches(true)}
                  type="button"
                >
                  Retry
                </button>
              </div>
            )}

            {actionError && (
              <div className="watch-error">{actionError}</div>
            )}

            <div className="watches-table-wrapper">
              <table className="watches-table">
                <thead>
                  <tr>
                    <th>PRODUCT</th>
                    <th>TRACKING CONDITION</th>
                    <th>CURRENT PRICE</th>
                    <th>STATUS</th>
                    <th>ACTIONS</th>
                  </tr>
                </thead>

                <tbody>
                  {loading ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        Loading your watches...
                      </td>
                    </tr>
                  ) : watches.length === 0 && !error ? (
                    <tr>
                      <td colSpan={5} className="empty-state">
                        No watches yet. Ask the AI assistant to create your
                        first watch.
                      </td>
                    </tr>
                  ) : (
                    watches.map((watch) => (
                      <tr key={watch.id}>
                        <td>
                          <div className="product-cell">
                            {watch.productImageUrl ? (
                              <img
                                src={watch.productImageUrl}
                                alt={watch.productName || "Product"}
                              />
                            ) : (
                              <div className="product-image-placeholder">
                                No image
                              </div>
                            )}

                            <div>
                              <strong>
                                {watch.productName || "Product"}
                              </strong>
                              <span>
                                {[watch.color, watch.size]
                                  .filter(Boolean)
                                  .join(" · ") || "Default variant"}
                              </span>
                            </div>
                          </div>
                        </td>

                        <td>{getCondition(watch)}</td>

                        <td className="price-cell">
                          {formatPrice(watch.currentPrice)}
                        </td>

                        <td>
                          <span
                            className={`status-pill ${
                              watch.isActive ? "active" : "paused"
                            }`}
                          >
                            {watch.isActive ? "Active" : "Paused"}
                          </span>
                        </td>

                        <td>
                          <div className="watch-actions">
                            <button
                              title={
                                watch.isActive ? "Pause watch" : "Resume watch"
                              }
                              disabled={processingWatchId === watch.id}
                              onClick={() => void handleToggleWatch(watch)}
                              type="button"
                            >
                              {processingWatchId === watch.id
                                ? "…"
                                : watch.isActive
                                  ? "Ⅱ"
                                  : "▶"}
                            </button>

                            <button
                              title="Delete watch"
                              disabled={processingWatchId === watch.id}
                              onClick={() =>
                                void handleDeleteWatch(watch.id)
                              }
                              type="button"
                            >
                              ×
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="table-footer">
              Showing {loading ? "—" : watches.length} watches

              <button
                onClick={() => void loadWatches(true)}
                disabled={loading}
                type="button"
              >
                Refresh ↻
              </button>
            </div>
          </section>

          {/* AI tip */}
          <section className="tip-card">
            <div className="tip-sparkle">✦</div>

            <div>
              <strong>Pro tip: Let AI do the research</strong>
              <p>
                Ask the assistant to compare products, analyze customer reviews
                or set up price alerts. Just describe what you're looking for.
              </p>
            </div>

            <button
              onClick={() => setChatOpen(true)}
              type="button"
            >
              Try it now →
            </button>
          </section>
        </div>
      </main>

      <ChatDrawer
        isOpen={chatOpen}
        onClose={() => setChatOpen(false)}
        accessToken={accessToken}
        onChatResponse={() => {
          void loadWatches();
          void loadNotifications();
        }}
      />
    </div>
  );
}
