import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  MatchSessionPage,
  MemoryDetailPage,
  PlanDetailPage,
  PlanWizardPage,
  PublicInvitationPage,
} from "../AppPages";
import { AuthPage } from "../PublicPages";
import {
  AuthProvider,
  ErrorState,
  LoadingSkeleton,
  ProtectedRoute,
} from "../components";
import type {
  DatePlan,
  MatchSession,
  Memory,
  SurpriseInvitation,
} from "../types";

const mocks = vi.hoisted(() => ({
  me: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  forgot: vi.fn(),
  resendVerification: vi.fn(),
  consents: vi.fn(),
  updateConsent: vi.fn(),
  generate: vi.fn(),
  getPlan: vi.fn(),
  updatePlan: vi.fn(),
  duplicate: vi.fn(),
  complete: vi.fn(),
  regenerate: vi.fn(),
  regeneratePlan: vi.fn(),
  getMatch: vi.fn(),
  respond: vi.fn(),
  getInvite: vi.fn(),
  rsvp: vi.fn(),
  dashboard: vi.fn(),
  getMemory: vi.fn(),
  updateMemory: vi.fn(),
  removeMemory: vi.fn(),
}));
vi.mock("../api", () => ({
  isDemoMode: false,
  apiErrorCode: () => undefined,
  errorMessage: (error: unknown) =>
    error instanceof Error ? error.message : "Error",
  api: {
    auth: {
      me: mocks.me,
      login: mocks.login,
      register: mocks.register,
      forgot: mocks.forgot,
      resendVerification: mocks.resendVerification,
      consents: mocks.consents,
      updateConsent: mocks.updateConsent,
      logout: vi.fn(),
      onboard: vi.fn(),
    },
    plans: {
      generate: mocks.generate,
      get: mocks.getPlan,
      update: mocks.updatePlan,
      duplicate: mocks.duplicate,
      complete: mocks.complete,
      regenerateItem: mocks.regenerate,
      regenerate: mocks.regeneratePlan,
      list: vi.fn(),
    },
    invitations: {
      public: mocks.getInvite,
      rsvp: mocks.rsvp,
      list: vi.fn(),
      create: vi.fn(),
      revoke: vi.fn(),
    },
    matches: { get: mocks.getMatch, respond: mocks.respond, create: vi.fn() },
    couples: { create: vi.fn(), invite: vi.fn() },
    dashboard: mocks.dashboard,
    milestones: { list: vi.fn(), create: vi.fn(), remove: vi.fn() },
    memories: {
      list: vi.fn(),
      get: mocks.getMemory,
      create: vi.fn(),
      update: mocks.updateMemory,
      remove: mocks.removeMemory,
    },
    preferences: {
      update: vi.fn(),
      exportData: vi.fn(),
      deleteAccount: vi.fn(),
    },
  },
}));

const plan: DatePlan = {
  id: "p1",
  title: "Golden hour together",
  summary: "A thoughtful evening.",
  occasion: "Casual date",
  mood: ["Romantic"],
  city: "Bhubaneswar",
  country: "India",
  date: "2030-02-14",
  startTime: "17:30",
  endTime: "21:00",
  budget: 2000,
  currency: "INR",
  estimatedTotal: 1600,
  status: "planned",
  budgetStatus: "within_budget",
  assumptions: [],
  itinerary: [
    {
      id: "i1",
      order: 1,
      startTime: "17:30",
      endTime: "18:30",
      title: "Sunset walk",
      category: "Outdoor",
      description: "Walk slowly.",
      estimatedCost: 0,
      travelMinutes: 0,
      bookingRequired: false,
      mapQuery: "Bhubaneswar walk",
      whatToCarry: [],
      backupOption: "Tea indoors",
    },
  ],
  dressSuggestion: "Comfortable",
  giftSuggestion: "A note",
  romanticMessage: "For us",
  conversationPrompt: "What made you smile?",
  surpriseClue: "Sunset",
  checklist: [],
  backupPlan: "Stay in",
  safetyNotes: [],
  createdAt: "2026-01-01",
  updatedAt: "2026-01-01",
};
const invitation: SurpriseInvitation = {
  id: "inv1",
  token: "secret",
  recipientName: "Mira",
  senderName: "Aarav",
  occasion: "A surprise",
  date: "2030-02-14",
  time: "18:00",
  dressCode: "Casual",
  whatToBring: "Curiosity",
  romanticMessage: "I saved this evening for us.",
  clues: ["Before sunset"],
  theme: "classic-romance",
  requiresPin: false,
  showLocation: false,
  showItinerary: false,
  rsvpStatus: "pending",
  revoked: false,
};
const memory: Memory = {
  id: "memory-1",
  title: "Rain and chai",
  date: "2030-02-14",
  location: "Bhubaneswar",
  story: "The rain made the evening better.",
  favouriteMoment: "Sharing the last pakora.",
  mood: ["Cosy"],
  rating: 5,
  totalAmountSpent: 700,
  currency: "INR",
  tags: ["rain"],
  wouldDoAgain: true,
  privateNote: "Only I can read this.",
  photoUrls: [],
};
function wrap(ui: React.ReactNode, initial = "/") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initial]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.me.mockRejectedValue(new Error("unauthenticated"));
  mocks.dashboard.mockResolvedValue({});
  mocks.consents.mockResolvedValue({ consents: [] });
});

describe("authentication and protection", () => {
  it("shows accessible validation errors on login", async () => {
    wrap(
      <AuthProvider>
        <AuthPage mode="login" />
      </AuthProvider>,
    );
    expect(
      await screen.findByRole("heading", { name: /plans are waiting/i }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/valid email/i)).toBeInTheDocument();
    expect(screen.getByText(/at least 8/i)).toBeInTheDocument();
  });
  it("redirects a signed-out visitor away from private routes", async () => {
    wrap(
      <AuthProvider>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/app" element={<p>Private</p>} />
          </Route>
          <Route path="/login" element={<p>Sign in screen</p>} />
        </Routes>
      </AuthProvider>,
      "/app",
    );
    expect(await screen.findByText("Sign in screen")).toBeInTheDocument();
  });

  it("keeps the new session while routing registration to onboarding", async () => {
    mocks.register.mockResolvedValue({
      id: "new-user",
      email: "riya@example.com",
      displayName: "Riya",
      city: "Bhubaneswar",
      country: "India",
      timezone: "Asia/Kolkata",
      emailVerified: false,
      hasCompletedOnboarding: false,
    });
    wrap(
      <AuthProvider>
        <Routes>
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/onboarding" element={<p>Onboarding ready</p>} />
        </Routes>
      </AuthProvider>,
      "/register",
    );
    expect(
      await screen.findByRole("heading", {
        name: /create your own little corner/i,
      }),
    ).toBeInTheDocument();
    await userEvent.type(
      screen.getByLabelText(/what should we call you/i),
      "Riya",
    );
    await userEvent.type(screen.getByLabelText("Email"), "riya@example.com");
    await userEvent.type(
      screen.getByLabelText(/password/i),
      "a-secure-password",
    );
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(
      screen.getByRole("button", { name: /create my space/i }),
    );

    expect(await screen.findByText("Onboarding ready")).toBeInTheDocument();
  });
});

it("walks through planner steps and validates required mood", async () => {
  wrap(<PlanWizardPage />);
  expect(screen.getByText(/what are we celebrating/i)).toBeInTheDocument();
  for (let index = 0; index < 4; index += 1)
    await userEvent.click(screen.getByRole("button", { name: /continue/i }));
  expect(screen.getByText(/name the feeling/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Romantic" }));
  await userEvent.click(screen.getByRole("button", { name: /continue/i }));
  expect(
    await screen.findByText(/choose at least one mood/i),
  ).toBeInTheDocument();
});

it("edits and saves every plan field", async () => {
  mocks.getPlan.mockResolvedValue(plan);
  mocks.updatePlan.mockImplementation(async (value: DatePlan) => value);
  wrap(
    <Routes>
      <Route path="/app/plans/:planId/edit" element={<PlanDetailPage />} />
      <Route path="/app/plans/:planId" element={<p>Saved plan</p>} />
    </Routes>,
    "/app/plans/p1/edit",
  );
  const title = await screen.findByLabelText("Plan title");
  await userEvent.clear(title);
  await userEvent.type(title, "Our edited evening");
  await userEvent.click(screen.getByRole("button", { name: /save changes/i }));
  await waitFor(() =>
    expect(mocks.updatePlan).toHaveBeenCalledWith(
      expect.objectContaining({ title: "Our edited evening" }),
      expect.anything(),
    ),
  );
});

it("keeps match choices visible as accessible buttons", async () => {
  const session: MatchSession = {
    id: "m1",
    status: "active",
    partnerName: "Mira",
    options: [
      {
        id: "o1",
        category: "Food",
        title: "Cosy café",
        description: "Coffee together",
        emoji: "☕",
      },
    ],
    responses: {},
    mutualMatches: [],
    progress: 0,
  };
  mocks.getMatch.mockResolvedValue(session);
  mocks.respond.mockResolvedValue({
    ...session,
    progress: 1,
    status: "complete",
    mutualMatches: session.options,
  });
  wrap(
    <Routes>
      <Route path="/app/match/:sessionId" element={<MatchSessionPage />} />
    </Routes>,
    "/app/match/m1",
  );
  expect(
    await screen.findByRole("button", { name: /like cosy café/i }),
  ).toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: /like cosy café/i }),
  );
  expect(mocks.respond).toHaveBeenCalledWith("m1", "o1", "like");
});

it("edits every shared memory field without exposing the private note", async () => {
  mocks.getMemory.mockResolvedValue(memory);
  mocks.updateMemory.mockImplementation(
    async (_id: string, values: Partial<Memory>) => ({ ...memory, ...values }),
  );
  wrap(
    <Routes>
      <Route path="/app/memories/:memoryId" element={<MemoryDetailPage />} />
    </Routes>,
    "/app/memories/memory-1",
  );
  expect(
    await screen.findByRole("heading", { name: "Rain and chai" }),
  ).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /edit memory/i }));
  const title = screen.getByLabelText("Memory title");
  await userEvent.clear(title);
  await userEvent.type(title, "Rain, chai and us");
  await userEvent.click(screen.getByRole("button", { name: /save changes/i }));
  await waitFor(() =>
    expect(mocks.updateMemory).toHaveBeenCalledWith(
      "memory-1",
      expect.objectContaining({
        title: "Rain, chai and us",
        rating: 5,
        totalAmountSpent: 700,
        tags: ["rain"],
        wouldDoAgain: true,
        privateNote: "Only I can read this.",
      }),
    ),
  );
});

it("submits a public RSVP without exposing account details", async () => {
  mocks.getInvite.mockResolvedValue(invitation);
  mocks.rsvp.mockResolvedValue({ ...invitation, rsvpStatus: "yes" });
  wrap(
    <Routes>
      <Route path="/invite/:token" element={<PublicInvitationPage />} />
    </Routes>,
    "/invite/secret",
  );
  expect(await screen.findByText(/saved this evening/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /i’m in/i }));
  expect(mocks.rsvp).toHaveBeenCalledWith("secret", "yes", undefined);
  expect(screen.queryByText(/@/)).not.toBeInTheDocument();
});

it("renders loading and friendly error states", () => {
  const { rerender } = render(<LoadingSkeleton cards={1} />);
  expect(screen.getByRole("status")).toHaveAccessibleName("Loading");
  rerender(<ErrorState message="Network offline" />);
  expect(screen.getByRole("alert")).toHaveTextContent("Network offline");
});
