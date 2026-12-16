
import { useEffect, useRef, useState } from "react";
import Dashboard from "./components/dashboard/Dashboard";
import {
  login,
  register,
  getCurrentUser,
  refreshAccessToken,
  clearAccessToken,
  logout,
  type AuthenticatedUser,
} from "./services/authService";
import "./index.css";

type AuthMode = "login" | "register";

function App() {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [currentUser, setCurrentUser] =
    useState<AuthenticatedUser | null>(null);
  const [initializing, setInitializing] = useState(true);

  const refreshPromise = useRef<Promise<string> | null>(null);

  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const isRegister = mode === "register";

  // Restore the user's session when the application starts.
  useEffect(() => {
    let isMounted = true;

    async function restoreSession() {
      try {
        if (!refreshPromise.current) {
          refreshPromise.current = refreshAccessToken();
        }

        const token = await refreshPromise.current;
        const user = getCurrentUser();

        if (!user) {
          throw new Error("Unable to restore user information.");
        }

        if (isMounted) {
          setAccessToken(token);
          setCurrentUser(user);
        }
      } catch {
        clearAccessToken();

        if (isMounted) {
          setAccessToken(null);
          setCurrentUser(null);
        }
      } finally {
        refreshPromise.current = null;

        if (isMounted) {
          setInitializing(false);
        }
      }
    }

    void restoreSession();

    return () => {
      isMounted = false;
    };
  }, []);

  // Handle session expiration from the API client.
  useEffect(() => {
    const handleSessionExpired = () => {
      setAccessToken(null);
      setCurrentUser(null);
      setPassword("");
      setConfirmPassword("");
    };

    window.addEventListener(
      "auth:session-expired",
      handleSessionExpired
    );

    return () => {
      window.removeEventListener(
        "auth:session-expired",
        handleSessionExpired
      );
    };
  }, []);

  // Handle login and registration.
  const handleSubmit = async (
    event: React.SubmitEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    setLoading(true);
    setError("");

    if (isRegister && password !== confirmPassword) {
      setError("Passwords do not match.");
      setLoading(false);
      return;
    }

    try {
      const result = isRegister
        ? await register({
            fullName: fullName.trim(),
            email: email.trim(),
            password,
          })
        : await login({
            email: email.trim(),
            password,
          });

      setAccessToken(result.token);

      setCurrentUser({
        userId: result.userId,
        email: result.email,
        fullName: result.fullName,
      });

      setPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : isRegister
            ? "Registration failed."
            : "Login failed."
      );
    } finally {
      setLoading(false);
    }
  };

  // Handle logout.
  const handleLogout = () => {
    logout();

    setAccessToken(null);
    setCurrentUser(null);
    setPassword("");
    setConfirmPassword("");
    setError("");
  };

  // Switch between login and registration.
  const switchMode = () => {
    setMode(isRegister ? "login" : "register");
    setError("");
    setPassword("");
    setConfirmPassword("");
  };

  if (initializing) {
    return (
      <main className="login-page">
        <p>Restoring your session...</p>
      </main>
    );
  }

  // Show Dashboard only when both token and user are available.
  if (accessToken && currentUser) {
    return (
      <Dashboard
        accessToken={accessToken}
        currentUser={currentUser}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <main className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <h1>ShopPilot</h1>

        <p>
          {isRegister
            ? "Create an account to start using your shopping assistant."
            : "Sign in to your shopping assistant."}
        </p>

        {isRegister && (
          <>
            <label htmlFor="fullName">Full Name</label>
            <input
              id="fullName"
              type="text"
              placeholder="Enter your full name"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              autoComplete="name"
              required
            />
          </>
        )}

        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          placeholder="Enter your email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          autoComplete="email"
          required
        />

        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          placeholder="Enter your password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete={
            isRegister ? "new-password" : "current-password"
          }
          required
        />

        {isRegister && (
          <>
            <label htmlFor="confirmPassword">
              Confirm Password
            </label>

            <input
              id="confirmPassword"
              type="password"
              placeholder="Confirm your password"
              value={confirmPassword}
              onChange={(event) =>
                setConfirmPassword(event.target.value)
              }
              autoComplete="new-password"
              required
            />
          </>
        )}

        {error && (
          <div className="login-error" role="alert">
            {error}
          </div>
        )}

        <button type="submit" disabled={loading}>
          {loading
            ? "Please wait..."
            : isRegister
              ? "Create Account"
              : "Sign in"}
        </button>

        <div className="auth-switch">
          {isRegister
            ? "Already have an account?"
            : "Don't have an account?"}

          <button
            type="button"
            className="auth-switch-button"
            onClick={switchMode}
            disabled={loading}
          >
            {isRegister ? "Sign in" : "Register"}
          </button>
        </div>
      </form>
    </main>
  );
}

export default App;
