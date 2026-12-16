
import { AGENT_API_URL } from "./api";
import { apiRequest } from "./apiClient";
import type { ChatRequest, ChatResponse } from "../types/chat";

async function readErrorMessage(response: Response): Promise<string> {
  const responseText = await response.text();

  if (!responseText) {
    return `Agent API request failed (${response.status}).`;
  }

  try {
    const parsed: unknown = JSON.parse(responseText);

    if (
      typeof parsed === "object" &&
      parsed !== null &&
      "detail" in parsed &&
      typeof parsed.detail === "string"
    ) {
      return parsed.detail;
    }

    if (
      typeof parsed === "object" &&
      parsed !== null &&
      "message" in parsed &&
      typeof parsed.message === "string"
    ) {
      return parsed.message;
    }
  } catch {
    console.error("Response is not valid JSON:", responseText);
  }

  return responseText;
}

export async function sendChatMessage(
  request: ChatRequest,
  _accessToken?: string
): Promise<ChatResponse> {
  // apiRequest reads the latest token from authService.
  // The optional argument preserves compatibility with existing callers.
  const response = await apiRequest(`${AGENT_API_URL}/agent/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    throw new Error(await readErrorMessage(response));
  }

  return (await response.json()) as ChatResponse;
}
