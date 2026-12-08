
export interface ChatRequest {
  message: string;
  conversation_id: string | null;
}

export interface ChatAnswerSection {
  title?: string;
  content?: string;
}

export interface ChatReview {
  rating?: number | string | null;
  title?: string | null;
  content?: string | null;
  text?: string | null;
  author?: string | null;
  date?: string | null;
  [key: string]: unknown;
}

export interface ChatAnswer {
  summary: string;
  sections: ChatAnswerSection[];
  reviews: ChatReview[];
}

export interface ChatResponse {
  conversation_id: string;
  answer: ChatAnswer;
  tool_results: unknown[];
  iteration_limit_reached: boolean;
}
