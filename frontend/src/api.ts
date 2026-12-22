import axios, { type AxiosRequestConfig } from "axios";
import type {
  DashboardData,
  DatePlan,
  CheckoutResponse,
  ConsentRecord,
  MatchChoice,
  MatchPlanInput,
  MatchOption,
  MatchResults,
  MatchSession,
  Memory,
  Milestone,
  PlanDraft,
  SurpriseInvitation,
  SubscriptionPlan,
  SubscriptionStatus,
  User,
} from "./types";

export const isDemoMode = import.meta.env.VITE_DEMO_MODE === "true";
const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "/api/v1",
  withCredentials: true,
  timeout: 30_000,
  headers: { Accept: "application/json", "Content-Type": "application/json" },
});
let refreshRequest: Promise<void> | null = null;
function refreshSession() {
  refreshRequest ??= ensureCsrf()
    .then(() => http.post("/auth/refresh/"))
    .then(() => undefined)
    .finally(() => {
      refreshRequest = null;
    });
  return refreshRequest;
}
http.interceptors.request.use((config) => {
  const csrf = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith("pmv_csrftoken="))
    ?.split("=")[1];
  if (csrf) config.headers.set("X-CSRFToken", decodeURIComponent(csrf));
  return config;
});
http.interceptors.response.use(undefined, async (error: unknown) => {
  if (!axios.isAxiosError(error)) return Promise.reject(error);
  const original = error.config as
    (AxiosRequestConfig & { _retried?: boolean }) | undefined;
  if (
    error.response?.status === 401 &&
    original &&
    !original._retried &&
    !original.url?.includes("auth/refresh")
  ) {
    original._retried = true;
    try {
      await refreshSession();
      return http.request(original);
    } catch {
      window.dispatchEvent(new Event("pmv:auth-expired"));
    }
  }
  return Promise.reject(error);
});

let csrfRequest: Promise<void> | null = null;
function hasCsrfCookie() {
  return document.cookie
    .split(";")
    .some((part) => part.trim().startsWith("pmv_csrftoken="));
}
export async function ensureCsrf(): Promise<void> {
  if (isDemoMode || hasCsrfCookie()) return;
  csrfRequest ??= http
    .get("/auth/csrf/")
    .then(() => undefined)
    .finally(() => {
      csrfRequest = null;
    });
  await csrfRequest;
}

async function request<T>(config: AxiosRequestConfig): Promise<T> {
  if (isDemoMode) {
    const { demoRequest } = await import("./demoAdapter");
    return demoRequest<T>(config);
  }
  const method = (config.method ?? "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) await ensureCsrf();
  const next =
    config.data === undefined
      ? config
      : { ...config, data: convertKeys(config.data, snakeCase) };
  if (config.data instanceof FormData)
    next.headers = { ...config.headers, "Content-Type": undefined };
  return convertKeys((await http.request<unknown>(next)).data, camelCase) as T;
}

function snakeCase(key: string) {
  return key.replace(/[A-Z]/g, (letter) => `_${letter.toLowerCase()}`);
}
function camelCase(key: string) {
  return key.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());
}
function convertKeys(
  value: unknown,
  keyTransform: (key: string) => string,
): unknown {
  if (
    value === null ||
    typeof value !== "object" ||
    value instanceof Blob ||
    value instanceof FormData ||
    value instanceof Date
  )
    return value;
  if (Array.isArray(value))
    return value.map((entry) => convertKeys(entry, keyTransform));
  return Object.fromEntries(
    Object.entries(value as Record<string, unknown>).map(([key, entry]) => [
      keyTransform(key),
      convertKeys(entry, keyTransform),
    ]),
  );
}
type PaginatedList<T> = {
  results: T[];
  next?: string | null;
};

const MAX_LIST_PAGES = 100;

function paginationUrl(originalUrl: string, nextUrl: string): string {
  const parsingBase = "https://pagination.invalid";
  const original = new URL(originalUrl, parsingBase);
  const next = new URL(nextUrl, parsingBase);
  if (!next.search)
    throw new Error("The API returned an invalid pagination link.");
  return `${original.pathname}${next.search}`;
}

async function listRequest<T>(config: AxiosRequestConfig): Promise<T[]> {
  if (!config.url) throw new Error("A list request requires an endpoint URL.");

  const results: T[] = [];
  const visited = new Set<string>();
  const originalUrl = config.url;
  let pageConfig = config;

  for (let page = 0; page < MAX_LIST_PAGES; page += 1) {
    const value = await request<T[] | PaginatedList<T>>(pageConfig);
    if (Array.isArray(value)) return [...results, ...value];
    if (!Array.isArray(value.results))
      throw new Error("The API returned an invalid paginated response.");

    results.push(...value.results);
    if (!value.next) return results;

    const nextUrl = paginationUrl(originalUrl, value.next);
    if (visited.has(nextUrl))
      throw new Error("The API returned a pagination cycle.");
    visited.add(nextUrl);
    pageConfig = { ...config, url: nextUrl, params: undefined };
  }

  throw new Error(`The API returned more than ${MAX_LIST_PAGES} list pages.`);
}
async function authRequest(config: AxiosRequestConfig): Promise<User> {
  const value = await request<User | { user: User }>(config);
  return "user" in value ? value.user : value;
}

const numeric = (value: unknown) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
};
function normalizePlan(value: DatePlan): DatePlan {
  return {
    ...value,
    budget: numeric(value.budget),
    estimatedTotal: numeric(value.estimatedTotal),
    itinerary: (value.itinerary ?? []).map((item) => ({
      ...item,
      order: numeric(item.order),
      estimatedCost: numeric(item.estimatedCost),
      travelMinutes: numeric(item.travelMinutes),
    })),
  };
}

export function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | {
          message?: string;
          detail?: string;
          error?: { code?: string; message?: string };
        }
      | undefined;
    if (!navigator.onLine)
      return "You appear to be offline. Your saved work is safe.";
    if (error.response?.status === 403 && !data?.error?.message)
      return "You don’t have permission to do that.";
    if (error.response?.status === 429)
      return "You’ve reached the current usage limit. Please try again later.";
    return (
      data?.error?.message ??
      data?.message ??
      data?.detail ??
      "Something went wrong. Please try again."
    );
  }
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}

export function apiErrorCode(error: unknown) {
  if (!axios.isAxiosError(error)) return undefined;
  const data = error.response?.data as
    { error?: { code?: string } } | undefined;
  return data?.error?.code;
}

export const api = {
  auth: {
    me: (signal?: AbortSignal) => authRequest({ url: "/users/me/", signal }),
    login: (data: { email: string; password: string }) =>
      authRequest({ url: "/auth/login/", method: "POST", data }),
    register: (data: {
      displayName: string;
      email: string;
      password: string;
      termsPrivacyConsent: true;
    }) => authRequest({ url: "/auth/register/", method: "POST", data }),
    logout: () => request<void>({ url: "/auth/logout/", method: "POST" }),
    forgot: (email: string) =>
      request<void>({
        url: "/auth/forgot-password/",
        method: "POST",
        data: { email },
      }),
    verifyEmail: (token: string) =>
      request<{ detail: string }>({
        url: "/auth/verify-email/",
        method: "POST",
        data: { token },
      }),
    resendVerification: () =>
      request<{ detail: string }>({
        url: "/auth/resend-verification/",
        method: "POST",
      }),
    resetPassword: (token: string, newPassword: string) =>
      request<{ detail: string }>({
        url: "/auth/reset-password/",
        method: "POST",
        data: { token, newPassword },
      }),
    onboard: (data: Record<string, unknown>) =>
      authRequest({
        url: "/users/me/",
        method: "PATCH",
        data: { ...data, hasCompletedOnboarding: true },
      }),
    update: (data: Record<string, unknown>) =>
      authRequest({ url: "/users/me/", method: "PATCH", data }),
    consents: () =>
      request<{ consents: ConsentRecord[] }>({ url: "/users/me/consents/" }),
    updateConsent: (granted: boolean) =>
      request<{ consents: ConsentRecord[] }>({
        url: "/users/me/consents/",
        method: "POST",
        data: { kind: "ai_processing", granted },
      }),
  },
  dashboard: async (signal?: AbortSignal) => {
    const data = await request<DashboardData>({ url: "/dashboard/", signal });
    return {
      ...data,
      nextPlan: data.nextPlan ? normalizePlan(data.nextPlan) : undefined,
      recentPlans: (data.recentPlans ?? []).map(normalizePlan),
    };
  },
  plans: {
    list: async (signal?: AbortSignal) =>
      (await listRequest<DatePlan>({ url: "/date-plans/", signal })).map(
        normalizePlan,
      ),
    get: async (id: string, signal?: AbortSignal) =>
      normalizePlan(
        await request<DatePlan>({ url: `/date-plans/${id}/`, signal }),
      ),
    create: async (data: Record<string, unknown>) =>
      normalizePlan(
        await request<DatePlan>({ url: "/date-plans/", method: "POST", data }),
      ),
    generate: async (
      data: PlanDraft,
      coupleId?: string,
      aiProcessingConsent?: true,
    ) =>
      normalizePlan(
        await request<DatePlan>({
          url: "/date-plans/generate/",
          method: "POST",
          data: isDemoMode
            ? { ...data, coupleId, aiProcessingConsent }
            : {
                occasion: data.customOccasion || data.occasion,
                country: data.country,
                city: data.city,
                area: data.locality,
                startLocation: data.startLocation,
                setting: data.setting,
                travelRadiusKm: data.radiusKm,
                date: data.date,
                startTime: data.startTime,
                durationMinutes: data.durationHours * 60,
                timingFlexibility: data.timing,
                dayPart: data.dayPart.toLowerCase(),
                totalBudget: data.budget,
                currency: data.currency,
                transportIncluded: data.transportIncluded,
                spendingLevel: data.spendingLevel,
                moods: data.moods,
                interests: data.interests,
                foodPreferences: data.foodPreferences
                  .split(",")
                  .map((value) => value.trim())
                  .filter(Boolean),
                dietaryPreference: data.diet,
                allergies: data.allergies
                  .split(",")
                  .map((value) => value.trim())
                  .filter(Boolean),
                activitiesToAvoid: data.avoid
                  .split(",")
                  .map((value) => value.trim())
                  .filter(Boolean),
                accessibilityRequirements: data.accessibility
                  .split(",")
                  .map((value) => value.trim())
                  .filter(Boolean),
                transportationMode: data.transportMode,
                indoorOutdoor: data.environment,
                alcoholFree: data.alcoholFree,
                privacyPreference: data.privacy,
                surpriseMode: data.surpriseMode,
                additionalNotes: data.notes,
                coupleId,
                aiProcessingConsent,
              },
          timeout: 60_000,
        }),
      ),
    update: async (plan: DatePlan) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/date-plans/${plan.id}/`,
          method: "PUT",
          data: plan,
        }),
      ),
    remove: (id: string) =>
      request<void>({ url: `/date-plans/${id}/`, method: "DELETE" }),
    duplicate: async (id: string) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/date-plans/${id}/duplicate/`,
          method: "POST",
        }),
      ),
    complete: async (id: string) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/date-plans/${id}/complete/`,
          method: "POST",
        }),
      ),
    calendar: (id: string) =>
      request<Blob>({
        url: `/date-plans/${id}/calendar/`,
        responseType: "blob",
      }),
    regenerateItem: async (planId: string, itemId: string) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/date-plans/${planId}/regenerate/`,
          method: "POST",
          data: { itemId },
        }),
      ),
    regenerate: async (id: string, aiProcessingConsent?: true) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/date-plans/${id}/regenerate/`,
          method: "POST",
          data: aiProcessingConsent ? { aiProcessingConsent } : {},
          timeout: 60_000,
        }),
      ),
  },
  couples: {
    list: () =>
      listRequest<{ id: string; name: string; city: string }>({
        url: "/couples/",
      }),
    create: (data: {
      name: string;
      city: string;
      relationshipStartDate?: string;
    }) => request<{ id: string }>({ url: "/couples/", method: "POST", data }),
    invite: (id: string, email: string) =>
      request<void>({
        url: `/couples/${id}/invite/`,
        method: "POST",
        data: { email },
      }),
    acceptInvitation: (token: string) =>
      request<{ id: string; name: string }>({
        url: "/couples/invitations/accept/",
        method: "POST",
        data: { token },
      }),
    leave: (id: string) =>
      request<void>({ url: `/couples/${id}/leave/`, method: "POST" }),
  },
  matches: {
    create: (data: { couple?: string; demo: boolean }) =>
      request<MatchSession>({
        url: "/match-sessions/",
        method: "POST",
        data,
      }),
    get: (id: string, signal?: AbortSignal) =>
      request<MatchSession>({ url: `/match-sessions/${id}/`, signal }),
    options: (id: string, signal?: AbortSignal) =>
      request<MatchOption[]>({ url: `/match-sessions/${id}/options/`, signal }),
    respond: (id: string, optionId: string, choice: MatchChoice) =>
      request<{ option: string; choice: MatchChoice }>({
        url: `/match-sessions/${id}/respond/`,
        method: "POST",
        data: { optionId, choice },
      }),
    submit: (id: string) =>
      request<{
        status: MatchSession["status"];
        ready: boolean;
        detail: string;
      }>({
        url: `/match-sessions/${id}/submit/`,
        method: "POST",
      }),
    results: (id: string, signal?: AbortSignal) =>
      request<MatchResults>({ url: `/match-sessions/${id}/results/`, signal }),
    generatePlan: async (
      id: string,
      data: MatchPlanInput,
      aiProcessingConsent?: true,
    ) =>
      normalizePlan(
        await request<DatePlan>({
          url: `/match-sessions/${id}/generate-plan/`,
          method: "POST",
          data: { ...data, aiProcessingConsent },
        }),
      ),
  },
  invitations: {
    list: async () =>
      (
        await listRequest<SurpriseInvitation>({ url: "/surprise-invitations/" })
      ).map((invite) => ({
        ...invite,
        // The API reports revocation as a revokedAt timestamp.
        revoked: invite.revoked ?? Boolean(invite.revokedAt),
      })),
    create: (data: {
      datePlan: string;
      recipientName: string;
      senderName: string;
      occasion?: string;
      dressCode?: string;
      whatToBring?: string;
      meetingLocation?: string;
      romanticMessage?: string;
      clues?: string[];
      theme: SurpriseInvitation["theme"];
      visibleFields: string[];
      pin?: string;
      revealAt?: string;
      expiresAt?: string;
    }) =>
      request<SurpriseInvitation>({
        url: "/surprise-invitations/",
        method: "POST",
        data,
      }),
    public: (token: string, pin?: string) =>
      request<SurpriseInvitation>({
        url: `/public/invitations/${token}/`,
        headers: pin ? { "X-Invitation-PIN": pin } : undefined,
      }),
    rsvp: (
      token: string,
      status: SurpriseInvitation["rsvpStatus"],
      pin?: string,
    ) =>
      request<SurpriseInvitation>({
        url: `/public/invitations/${token}/rsvp/`,
        method: "POST",
        data: { status },
        headers: pin ? { "X-Invitation-PIN": pin } : undefined,
      }),
    calendar: (token: string, pin?: string) =>
      request<Blob>({
        url: `/public/invitations/${token}/calendar/`,
        responseType: "blob",
        headers: pin ? { "X-Invitation-PIN": pin } : undefined,
      }),
    revoke: (id: string) =>
      request<void>({
        url: `/surprise-invitations/${id}/revoke/`,
        method: "POST",
      }),
  },
  milestones: {
    list: () => listRequest<Milestone>({ url: "/milestones/" }),
    create: (data: Omit<Milestone, "id">) =>
      request<Milestone>({ url: "/milestones/", method: "POST", data }),
    remove: (id: string) =>
      request<void>({ url: `/milestones/${id}/`, method: "DELETE" }),
  },
  memories: {
    list: () => listRequest<Memory>({ url: "/memories/" }),
    get: (id: string) => request<Memory>({ url: `/memories/${id}/` }),
    create: (
      data: Omit<Memory, "id" | "photoUrls" | "coverUrl"> & {
        datePlan?: string;
      },
    ) => request<Memory>({ url: "/memories/", method: "POST", data }),
    update: (
      id: string,
      data: Partial<Omit<Memory, "id" | "photoUrls" | "coverUrl">>,
    ) =>
      request<Memory>({
        url: `/memories/${id}/`,
        method: "PATCH",
        data,
      }),
    uploadImage: (memoryId: string, file: File) => {
      const data = new FormData();
      data.append("memory", memoryId);
      data.append("image", file);
      return request<{ id: string; downloadUrl: string }>({
        url: "/memory-images/",
        method: "POST",
        data,
      });
    },
    remove: (id: string) =>
      request<void>({ url: `/memories/${id}/`, method: "DELETE" }),
  },
  preferences: {
    list: () =>
      listRequest<Record<string, unknown>>({ url: "/users/preferences/" }),
    update: (data: Record<string, unknown>) =>
      request<Record<string, unknown>>({
        url: "/users/preferences/",
        method: "PUT",
        data,
      }),
    exportData: () =>
      request<Blob>({ url: "/users/me/export/", responseType: "blob" }),
    deleteAccount: (password: string, confirmation: string) =>
      request<void>({
        url: "/users/me/",
        method: "DELETE",
        data: { password, confirmation },
      }),
  },
  subscription: {
    current: () =>
      request<SubscriptionStatus>({
        url: "/subscriptions/current/",
      }),
    plans: () => request<SubscriptionPlan[]>({ url: "/subscriptions/plans/" }),
    checkout: (plan: "premium" | "founding_lifetime", idempotencyKey: string) =>
      request<CheckoutResponse>({
        url: "/subscriptions/checkout/",
        method: "POST",
        data: { plan, idempotencyKey },
      }),
    verify: (data: {
      razorpayOrderId: string;
      razorpayPaymentId: string;
      razorpaySignature: string;
    }) =>
      request<{ paymentOrder: unknown; subscription: SubscriptionStatus }>({
        url: "/subscriptions/verify/",
        method: "POST",
        data,
      }),
  },
  public: {
    contact: (data: {
      name: string;
      email: string;
      subject?: string;
      message: string;
      website?: string;
    }) =>
      request<{ detail: string }>({
        url: "/public/contact/",
        method: "POST",
        data,
      }),
  },
};
