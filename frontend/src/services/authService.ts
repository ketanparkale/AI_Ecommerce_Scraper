
const API_BASE_URL = "http://localhost:5284/api/auth";

const ACCESS_TOKEN_KEY = "accessToken";
const USER_KEY = "user";

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  fullName: string;
  email: string;
  password: string;
}

export interface AuthenticatedUser {
  userId: string;
  email: string;
  fullName: string;
}

export interface AuthResponse extends AuthenticatedUser {
  token: string;
}

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getCurrentUser(): AuthenticatedUser | null {
  const storedUser = localStorage.getItem(USER_KEY);

  if (!storedUser) {
    return null;
  }

  try {
    return JSON.parse(storedUser) as AuthenticatedUser;
  } catch {
    localStorage.removeItem(USER_KEY);
    return null;
  }
}

function saveAuthentication(data: AuthResponse): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, data.token);

  const user: AuthenticatedUser = {
    userId: data.userId,
    email: data.email,
    fullName: data.fullName,
  };

  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAccessToken(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function readResponse<T>(response: Response): Promise<T | null> {
  return response.json().catch(() => null) as Promise<T | null>;
}

function getErrorMessage(data: any, fallback: string): string {
  if (typeof data?.message === "string") return data.message;
  if (typeof data?.title === "string") return data.title;
  return fallback;
}

async function authRequest(
  endpoint: string,
  payload: LoginRequest | RegisterRequest
): Promise<AuthResponse> {
  const response = await fetch(`${API_BASE_URL}/${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  const data = await readResponse<AuthResponse>(response);

  if (!response.ok) {
    throw new Error(
      getErrorMessage(data, "Authentication failed. Please try again.")
    );
  }

  if (
    !data?.token ||
    !data.userId ||
    !data.email ||
    !data.fullName
  ) {
    throw new Error("The authentication response is missing user information.");
  }

  saveAuthentication(data);
  return data;
}

export function login(request: LoginRequest): Promise<AuthResponse> {
  return authRequest("login", request);
}

export function register(request: RegisterRequest): Promise<AuthResponse> {
  return authRequest("register", request);
}

export async function refreshAccessToken(): Promise<string> {
  try {
    const response = await fetch(`${API_BASE_URL}/refresh`, {
      method: "POST",
      credentials: "include",
    });

    const data = await readResponse<AuthResponse>(response);

    if (
      !response.ok ||
      !data?.token ||
      !data.userId ||
      !data.email ||
      !data.fullName
    ) {
      throw new Error("Session expired. Please log in again.");
    }

    saveAuthentication(data);
    return data.token;
  } catch (error) {
    clearAccessToken();
    throw error;
  }
}

export function logout(): void {
  clearAccessToken();

  void fetch(`${API_BASE_URL}/logout`, {
    method: "POST",
    credentials: "include",
  }).catch((error) => {
    console.error("Backend logout request failed:", error);
  });
}
