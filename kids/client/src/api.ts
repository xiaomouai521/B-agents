import AsyncStorage from "@react-native-async-storage/async-storage";
import Constants from "expo-constants";

const BASE =
  process.env.EXPO_PUBLIC_API_BASE ||
  (Constants.expoConfig?.extra as { apiBase?: string } | undefined)?.apiBase ||
  "http://localhost:8080/api/v1";

const KEY = "starsproud.session";

export type Child = {
  id: string;
  name: string;
  age: number;
  avatar: string;
  daily_goal: number;
  level: { id: string; name: string; cefr: string; accent: string };
};

export type Me = {
  child: Child;
  progress: {
    xp: number;
    coins: number;
    level: { name: string; name_zh: string; progress: number; next_at: number | null; next_name: string | null };
    garden: { stage: string; label: string; emoji: string; points: number; progress: number; next_at: number | null };
    mastery: { mastered: number; total: number; percent: number; skills: Record<string, { mastered: number; total: number; percent: number }> };
  };
  habit: {
    streak: number;
    best: number;
    freezes: number;
    today_minutes: number;
    goal_minutes: number;
    goal_done: boolean;
    message: string;
    intention?: { cue: string; time: string; days: number[] } | null;
  };
  today: { answered: number; correct: number; accuracy: number; speaking: number; reviews: number; minutes: number };
  quests: { daily: Quest[]; weekly: Quest[] };
  badges: { id: string; name_zh: string; emoji: string; desc: string; earned: boolean }[];
  review_due: number;
  plan?: "free" | "plus" | "family";
  quota?: Record<"chat" | "story", BillingQuota>;
};

export type Quest = { id: string; title: string; title_en: string; emoji: string; target: number; progress: number; done: boolean };

export type Item = {
  id: string;
  type: "word" | "sentence" | "phonics" | "dialogue" | "story";
  text: string;
  answer: string;
  emoji: string;
  difficulty: number;
  skills: string[];
  options?: string[];
};

/** 复习课的三段式步骤：重认 → 回忆 → 造句 */
export type Step = {
  step_id: string;
  item_id: string;
  stage: "recognize" | "recall" | "produce" | "practice";
  stage_title?: string | null;
  stage_why?: string | null;
  instruction: string;
  mode: "choice" | "type" | "speak";
  emoji: string;
  text: string;
  zh: string;
  prompt?: string | null;
  options?: string[];
  /** 仅 produce 阶段下发，默认折叠 */
  scaffold?: string | null;
};

export type Lesson = {
  session_id: string;
  items: Item[];
  /** 复习课才有；常规课为空数组 */
  steps?: Step[];
  plan: { phase: string; title: string; why: string; minutes: number }[];
  estimated_minutes: number;
  level: { id: string; cefr: string; accent: string };
  kind: "lesson" | "review";
  /** 没有到期复习卡时，服务端会退回常规课并置为 true */
  review_fallback?: boolean;
};

export type PronounceStatus = {
  provider: "text" | "azure";
  phoneme_level: boolean;
  accepted_mime: string[];
  fallback: "text";
};

export type PhonemeScore = { phoneme: string; score: number };

export type AudioFeedback = {
  score: number;
  level: string;
  message: string;
  accuracy?: number;
  fluency?: number;
  completeness?: number;
  prosody?: number;
  word_scores?: { word: string; score: number }[];
  phonemes?: PhonemeScore[];
  tips: string[];
  transcript: string;
  provider: "azure" | "text";
};

export type AnswerFeedback = {
  correct: boolean;
  /** 同一个 client_event_id 重放时为 true，XP 不会重复发放 */
  replayed?: boolean;
  stage?: string;
  expected: string;
  zh: string;
  xp: number;
  message: string;
  growth_tip: string;
  score?: number;
  tips?: string[];
  new_badges?: { emoji: string; name_zh: string; desc: string }[];
};

export type ReaderSummary = {
  unit_id: string;
  title: string;
  title_zh: string;
  word_count: number;
  minutes: number;
  done: boolean;
  correct: boolean | null;
};

export type Reader = {
  unit_id: string;
  unit_title: string;
  title: string;
  title_zh: string;
  text: string;
  word_count: number;
  minutes: number;
  glossary: { word: string; zh: string }[];
  question: { prompt: string; prompt_zh: string; options: string[] } | null;
  done: boolean;
};

export type StorySummary = {
  id: string;
  level: string;
  theme: string;
  theme_zh: string;
  emoji: string;
  title: string;
  title_zh: string;
  word_count: number;
  minutes: number;
  done: boolean;
  correct: boolean | null;
};

export type Story = StorySummary & {
  paragraphs: string[];
  text: string;
  glossary: { word: string; zh: string }[];
  questions: { prompt: string; prompt_zh: string; options: string[] }[];
  talk: string;
};

export type PrivacyPolicy = {
  version: string;
  summary: string;
  collect: string[];
  never_collect: string[];
  retention: string;
  guardian_rights: string[];
  children_rights: string;
};

export type BillingQuota = { kind: string; label: string; used: number; limit: number; left: number; period: "day" | "total" };

export type BillingPlan = {
  id: "free" | "plus" | "family";
  name: string;
  name_zh: string;
  tagline: string;
  price: { month: number; year: number };   // 分
  quota: Record<string, number>;
  features: string[];
  recommended: boolean;
};

export type BillingState = {
  plan: "free" | "plus" | "family";
  plan_name: string;
  expires_at: string | null;
  days_left: number;
  quotas: BillingQuota[];
  receipts: { id: string; plan: string; plan_name: string; cycle: string; amount_cents: number; status: string; started_at: string; expires_at: string }[];
};

export type Session = { token: string; role: "child" | "parent"; child?: Child; parentToken?: string; familyCode?: string };

/** 服务端错误：402 配额用尽时会带结构化 payload（升级提示），UI 据此渲染。 */
export class ApiError extends Error {
  status: number;
  payload: any;
  constructor(message: string, status: number, payload: any) {
    super(message);
    this.status = status;
    this.payload = payload;
  }
}

let session: Session | null = null;

export async function loadSession(): Promise<Session | null> {
  if (session) return session;
  const raw = await AsyncStorage.getItem(KEY);
  session = raw ? (JSON.parse(raw) as Session) : null;
  return session;
}

export async function saveSession(next: Session | null) {
  session = next;
  if (next) await AsyncStorage.setItem(KEY, JSON.stringify(next));
  else await AsyncStorage.removeItem(KEY);
}

function toApiError(data: any, status: number): ApiError {
  const detail = data?.detail;
  const message = typeof detail === "string" ? detail : detail?.message || "网络开小差了，再试一次";
  return new ApiError(message, status, typeof detail === "object" ? detail : null);
}

async function request<T>(path: string, init: { method?: string; body?: unknown; as?: "child" | "parent" } = {}): Promise<T> {
  const s = await loadSession();
  const token = init.as === "parent" ? s?.parentToken : s?.token;
  const res = await fetch(`${BASE}${path}`, {
    method: init.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: init.body ? JSON.stringify(init.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw toApiError(data, res.status);
  return data as T;
}

export const api = {
  createFamily: (pin: string) => request<{ family_id: string; family_code: string; token: string }>("/auth/family", { method: "POST", body: { pin } }),
  login: (code: string, pin: string) =>
    request<{ token: string; code: string; children: Child[] }>("/auth/login", { method: "POST", body: { code, pin } }),
  createChild: (parentToken: string, body: { name: string; age: number; daily_goal: number; consent: boolean }) =>
    fetch(`${BASE}/children`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${parentToken}` },
      body: JSON.stringify(body),
    }).then(async (r) => {
      const d = await r.json();
      if (!r.ok) throw toApiError(d, r.status);
      return d as { child: Child };
    }),
  selectChild: (parentToken: string, childId: string) =>
    fetch(`${BASE}/children/${childId}/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${parentToken}` },
    }).then(async (r) => {
      const d = await r.json();
      if (!r.ok) throw toApiError(d, r.status);
      return d as { child: Child; token: string };
    }),
  me: () => request<Me>("/me"),
  startLesson: (kind: "lesson" | "review" = "lesson") => request<Lesson>("/lesson/start", { method: "POST", body: { kind } }),
  answer: (
    sessionId: string,
    body: { item_id?: string; step_id?: string; response: string; mode: string; latency_ms?: number; client_event_id?: string }
  ) => request<AnswerFeedback>(`/lesson/${sessionId}/answer`, { method: "POST", body }),
  pronounceStatus: () => request<PronounceStatus>("/tutor/pronounce/status"),
  /** 音频需转 base64（wav/ogg），未配置 Azure 时服务端返回 503，客户端应回落文本评测 */
  pronounceAudio: (target: string, audioBase64: string, mime = "audio/wav") =>
    request<AudioFeedback>("/tutor/pronounce-audio", { method: "POST", body: { target, audio_base64: audioBase64, mime } }),
  pronounceText: (target: string, transcript: string) =>
    request<AudioFeedback>("/tutor/pronounce", { method: "POST", body: { target, transcript } }),
  complete: (sessionId: string, minutes: number) => request<any>(`/lesson/${sessionId}/complete`, { method: "POST", body: { minutes } }),
  chat: (message: string) => request<{ reply: string; reply_zh: string; target_words: string[]; question: string; source: string }>("/tutor/chat", { method: "POST", body: { message } }),
  story: (theme: string) => request<{ text: string; followups: string[] }>("/tutor/story", { method: "POST", body: { theme } }),
  dailyCard: () => request<{ text: string; zh: string; emoji: string; parent_prompt: string }>("/tutor/daily-card"),
  intention: (cue: string, time: string) => request("/habits/intention", { method: "POST", body: { cue, time_of_day: time, days: [0, 1, 2, 3, 4, 5, 6] } }),
  readers: () => request<{ level: string; cefr: string; readers: ReaderSummary[]; done: number }>("/reader"),
  reader: (unitId: string) => request<Reader>(`/reader/${unitId}`),
  readerAnswer: (unitId: string, response: string) =>
    request<{ correct: boolean; answer: string; explain_zh: string; xp: number; already_done: boolean }>(
      `/reader/${unitId}/answer`,
      { method: "POST", body: { response } }
    ),
  stories: () => request<{ level: string; cefr: string; total: number; done: number; themes: { id: string; label: string }[]; stories: StorySummary[] }>("/stories"),
  story: (storyId: string) => request<Story>(`/stories/${storyId}`),
  storyAnswer: (storyId: string, response: string) =>
    request<{ correct: boolean; answer: string; explain_zh: string; xp: number; already_done: boolean }>(
      `/stories/${storyId}/answer`,
      { method: "POST", body: { response } }
    ),
  privacy: () => request<PrivacyPolicy>("/privacy"),
  exportChild: (childId: string) => request<any>(`/parent/export/${childId}`, { as: "parent" }),
  deleteChild: (childId: string) => request<any>(`/parent/children/${childId}`, { method: "DELETE", as: "parent" }),
  parentOverview: () => request<any>("/parent/overview", { as: "parent" }),
  parentReport: (childId: string) => request<any>(`/parent/report/${childId}`, { as: "parent" }),
  billingPlans: () =>
    request<{ currency: string; plans: BillingPlan[]; cycles: { id: string; name: string; days: number }[]; sandbox: boolean; note: string }>(
      "/billing/plans"
    ),
  billingMe: () => request<BillingState>("/billing/me", { as: "parent" }),
  checkout: (plan: "plus" | "family", cycle: "month" | "year") =>
    request<{ receipt_id: string; plan: string; plan_name: string; amount_cents: number; sandbox: boolean; expires_at: string; entitlement: BillingState }>(
      "/billing/checkout",
      { method: "POST", body: { plan, cycle }, as: "parent" }
    ),
  cancelPlan: () => request<BillingState>("/billing/cancel", { method: "POST", as: "parent" }),
  setGoal: (childId: string, minutes: number) =>
    request(`/parent/children/${childId}/goal`, { method: "POST", body: { minutes }, as: "parent" }),
};
