
import { useEffect, useRef, useState } from "react";
import { sendChatMessage } from "../../services/chatService";
import type {
  ChatAnswer,
  ChatResponse,
  ChatReview,
} from "../../types/chat";
import "./ChatDrawer.css";

interface Message {
  id: string;
  role: "user" | "assistant";
  content?: string;
  answer?: ChatAnswer;
  iterationLimitReached?: boolean;
}

interface ChatDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  accessToken: string;
  onChatResponse: () => void;
}

const INITIAL_MESSAGE: Message = {
  id: "welcome",
  role: "assistant",
  content:
    "Hello! I'm your shopping assistant. I can help you find products, analyze reviews, and track prices.",
};

function getReviewText(review: ChatReview): string {
  if (typeof review.content === "string") return review.content;
  if (typeof review.text === "string") return review.text;
  return "";
}

function ReviewCard({ review }: { review: ChatReview }) {
  const reviewText = getReviewText(review);

  return (
    <article className="chat-review-card">
      {review.title && <h5>{review.title}</h5>}

      {review.rating !== undefined && review.rating !== null && (
        <span className="chat-review-rating">
          Rating: {review.rating}
        </span>
      )}

      {reviewText && <p>{reviewText}</p>}

      {review.author && (
        <span className="chat-review-author">
          — {review.author}
        </span>
      )}

      {review.date && (
        <span className="chat-review-date">{review.date}</span>
      )}
    </article>
  );
}

function AssistantAnswer({
  answer,
  iterationLimitReached,
}: {
  answer: ChatAnswer;
  iterationLimitReached?: boolean;
}) {
  return (
    <div className="chat-answer">
      {answer.summary && (
        <p className="chat-answer-summary">{answer.summary}</p>
      )}

      {answer.sections?.map((section, index) => (
        <section className="chat-answer-section" key={index}>
          {section.title && <h4>{section.title}</h4>}
          {section.content && <p>{section.content}</p>}
        </section>
      ))}

      {answer.reviews?.length > 0 && (
        <section className="chat-reviews">
          <h4>Reviews</h4>
          {answer.reviews.map((review, index) => (
            <ReviewCard key={index} review={review} />
          ))}
        </section>
      )}

      {iterationLimitReached && (
        <p className="chat-limit-notice">
          I reached the processing limit for this request. You can ask me
          to narrow down the question or try again.
        </p>
      )}
    </div>
  );
}

export default function ChatDrawer({
  isOpen,
  onClose,
  accessToken,
  onChatResponse,
}: ChatDrawerProps) {
  const [messages, setMessages] = useState<Message[]>([INITIAL_MESSAGE]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus();
    }
  }, [isOpen]);

  const handleNewChat = () => {
    // Avoid resetting the conversation while a request is in progress.
    if (loading) return;

    setMessages([
      {
        ...INITIAL_MESSAGE,
        id: crypto.randomUUID(),
      },
    ]);

    // A null conversation ID tells the backend to create a new conversation.
    setConversationId(null);

    setInput("");
    setError("");

    inputRef.current?.focus();
  };

  const handleSend = async () => {
    const message = input.trim();

    if (!message || loading) return;

    if (!accessToken) {
      setError("Please log in before using the AI assistant.");
      return;
    }

    setInput("");
    setError("");

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: "user",
      content: message,
    };

    setMessages((previous) => [...previous, userMessage]);
    setLoading(true);

    try {
      const response: ChatResponse = await sendChatMessage(
        {
          message,
          conversation_id: conversationId,
        },
        accessToken
      );

      setConversationId(response.conversation_id);

      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          answer: response.answer,
          iterationLimitReached: response.iteration_limit_reached,
        },
      ]);

      // Refresh the dashboard after the agent has completed its response.
      // This also handles cases where the response created a watch.
      onChatResponse();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach the AI assistant. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      className="chat-overlay"
      onClick={onClose}
      role="presentation"
    >
      <aside
        className="chat-drawer"
        onClick={(event) => event.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="AI shopping assistant"
      >
        <header className="chat-header">
          <div className="chat-header-info">
            <div className="chat-avatar">AI</div>
            <div>
              <h3>AI Assistant</h3>
              <span className="chat-status">● Online</span>
            </div>
          </div>

          <div className="chat-header-actions">
            <button
              className="chat-new-button"
              onClick={handleNewChat}
              disabled={loading}
              type="button"
              title="Start a new conversation"
            >
              <span aria-hidden="true">＋</span>
              New Chat
            </button>

            <button
              className="chat-close"
              onClick={onClose}
              aria-label="Close chat"
              type="button"
            >
              ×
            </button>
          </div>
        </header>

        <div className="chat-messages" aria-live="polite">
          {messages.map((message) => (
            <div
              key={message.id}
              className={`chat-message ${message.role}`}
            >
              {message.role === "user" ? (
                <p>{message.content}</p>
              ) : message.answer ? (
                <AssistantAnswer
                  answer={message.answer}
                  iterationLimitReached={message.iterationLimitReached}
                />
              ) : (
                <p>{message.content}</p>
              )}
            </div>
          ))}

          {loading && (
            <div className="chat-message assistant chat-thinking">
              <span className="chat-spinner" />
              Thinking...
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {error && (
          <div className="chat-error" role="alert">
            {error}
          </div>
        )}

        <div className="chat-input-area">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void handleSend();
            }}
          >
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void handleSend();
                }
              }}
              placeholder="Ask about a product..."
              disabled={loading}
              rows={1}
              aria-label="Message"
            />

            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send message"
            >
              ↑
            </button>
          </form>

          <p>AI responses may not always be accurate.</p>
        </div>
      </aside>
    </div>
  );
}
