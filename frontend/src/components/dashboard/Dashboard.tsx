
import { useCallback, useEffect, useRef, useState } from "react";
import ChatDrawer from "../chat/ChatDrawer";
import type { AuthenticatedUser } from "../../services/authService";
import {
  deleteWatch,
  getWatches,
  pauseWatch,
  resumeWatch,
  type ProductWatch,
} from "../../services/watchService";
import "./Dashboard.css";

interface DashboardProps {
  accessToken: string;
  currentUser: AuthenticatedUser;
  onLogout: () => void;
}

const POLLING_INTERVAL = 30_000;

function formatPrice(price: number | null | undefined): string {
  if (price == null) {
    return "—";
  }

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
      watch.color ? watch.color : null,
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

  const [chatOpen, setChatOpen] = useState(false);
  const [watches, setWatches] = useState<ProductWatch[]>([]);
  const [activeNav, setActiveNav] = useState("Dashboard");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [processingWatchId, setProcessingWatchId] =
    useState<string | null>(null);

  // Fetch watches from the backend.
  const loadWatches = useCallback(
    async (showLoading = false): Promise<void> => {
      if (!accessToken || pollingInProgress.current) {
        return;
      }

      pollingInProgress.current = true;

      if (showLoading) {
        setLoading(true);
      }

      try {
        const data = await getWatches(accessToken);

        setWatches(data);
        setError("");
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

  // Automatically refresh watches every 30 seconds.
  useEffect(() => {
    if (!accessToken) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    const poll = async (showLoading = false): Promise<void> => {
      if (cancelled) {
        return;
      }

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

  const handleDeleteWatch = async (id: string) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this watch?"
    );

    if (!confirmed) {
      return;
    }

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

  const activeCount = watches.filter((watch) => watch.isActive).length;
  const pausedCount = watches.length - activeCount;

  return (
    <div className="dashboard-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">E</div>
          <span>
            Shop<span className="brand-highlight">Pilot</span>
          </span>
        </div>

        <div className="sidebar-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {[
            { name: "Dashboard", icon: "▦" },
            { name: "My Watches", icon: "◎" },
            { name: "Chat History", icon: "◷" },
          ].map((item) => (
            <button
              key={item.name}
              className={`nav-item ${
                activeNav === item.name ? "selected" : ""
              }`}
              onClick={() => setActiveNav(item.name)}
            >
              <span>{item.icon}</span>
              {item.name}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-label">ACCOUNT</div>

          <button
            className={`nav-item ${
              activeNav === "Profile" ? "selected" : ""
            }`}
            onClick={() => setActiveNav("Profile")}
          >
            <span>♙</span>
            Profile
          </button>

          <button className="nav-item logout-item" onClick={onLogout}>
            <span>↪</span>
            Logout
          </button>

          <div className="sidebar-help">
            <div className="help-icon">✦</div>
            <strong>Need help?</strong>
            <p>Ask our AI assistant anything about shopping.</p>
            <button onClick={() => setChatOpen(true)}>
              Ask assistant →
            </button>
          </div>
        </div>
      </aside>

      <main className="dashboard-main">
        <header className="topbar">
          <div className="breadcrumb">Workspace / {activeNav}</div>

          <div className="topbar-right">
            <div className="profile-chip">
              <div className="profile-avatar">
                {(currentUser.fullName || "U")
                  .charAt(0)
                  .toUpperCase()}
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
              className="primary-button"
              onClick={() => setChatOpen(true)}
            >
              <span>✦</span> Start a Chat
            </button>
          </section>

          <section className="summary-grid">
            <div className="summary-card">
              <div className="summary-card-top">
                <span>Total Watches</span>
                <div className="summary-icon purple">◎</div>
              </div>
              <strong>{loading ? "—" : watches.length}</strong>
              <small>All your tracked products</small>
            </div>

            <div className="summary-card">
              <div className="summary-card-top">
                <span>Active Watches</span>
                <div className="summary-icon blue">✓</div>
              </div>
              <strong>{loading ? "—" : activeCount}</strong>
              <small>Currently monitoring</small>
            </div>

            <div className="summary-card">
              <div className="summary-card-top">
                <span>Paused Watches</span>
                <div className="summary-icon orange">Ⅱ</div>
              </div>
              <strong>{loading ? "—" : pausedCount}</strong>
              <small>Not currently monitoring</small>
            </div>
          </section>

          <section className="watches-section">
            <div className="section-heading">
              <div>
                <h2>My Watches</h2>
                <p>
                  Keep an eye on the products that matter to you.
                </p>
              </div>

              <button
                className="secondary-button"
                onClick={() => setChatOpen(true)}
              >
                + Create watch with AI
              </button>
            </div>

            {error && (
              <div className="watch-error">
                <p>{error}</p>
                <button onClick={() => void loadWatches(true)}>
                  Retry
                </button>
              </div>
            )}

            {actionError && (
              <div className="watch-error">
                {actionError}
              </div>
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
              >
                Refresh ↻
              </button>
            </div>
          </section>

          <section className="tip-card">
            <div className="tip-sparkle">✦</div>

            <div>
              <strong>Pro tip: Let AI do the research</strong>
              <p>
                Ask the assistant to compare products, analyze customer reviews
                or set up price alerts. Just describe what you're looking for.
              </p>
            </div>

            <button onClick={() => setChatOpen(true)}>
              Try it now →
            </button>
          </section>
        </div>
      </main>

      <ChatDrawer
        isOpen={chatOpen}
        onClose={() => setChatOpen(false)}
        accessToken={accessToken}
      />
    </div>
  );
}
