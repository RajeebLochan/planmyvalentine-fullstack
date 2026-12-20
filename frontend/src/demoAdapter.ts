import type { AxiosRequestConfig } from "axios";
import type {
  ConsentRecord,
  DashboardData,
  DatePlan,
  MatchChoice,
  MatchOption,
  MatchSession,
  Memory,
  Milestone,
  PlanDraft,
  SurpriseInvitation,
  User,
} from "./types";

type Store = {
  user: User | null;
  couple: {
    id: string;
    name: string;
    city: string;
    relationshipStartDate?: string;
    partner?: { displayName: string; status: "joined" | "invited" };
  } | null;
  plans: DatePlan[];
  matches: MatchSession[];
  invitations: SurpriseInvitation[];
  milestones: Milestone[];
  memories: Memory[];
  consents: ConsentRecord[];
};
const KEY = "pmv-demo-v2";
const id = () => crypto.randomUUID();
const isoDay = (offset = 0) => {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return date.toISOString().slice(0, 10);
};
const options: MatchOption[] = [
  {
    id: "match-1",
    category: "Food",
    title: "Cosy café",
    description: "Slow coffee, dessert and a tucked-away table",
    emoji: "☕",
  },
  {
    id: "match-2",
    category: "Food",
    title: "Street-food trail",
    description: "Share a few favourites around town",
    emoji: "🥟",
  },
  {
    id: "match-3",
    category: "Activity",
    title: "Pottery together",
    description: "Make something imperfect and memorable",
    emoji: "🏺",
  },
  {
    id: "match-4",
    category: "Place",
    title: "Golden-hour walk",
    description: "Open air, soft light and nowhere to rush",
    emoji: "🌤️",
  },
  {
    id: "match-5",
    category: "Mood",
    title: "Playful",
    description: "Games, laughter and friendly competition",
    emoji: "🎲",
  },
  {
    id: "match-6",
    category: "Budget",
    title: "Under ₹2,000",
    description: "Thoughtful without stretching the month",
    emoji: "✨",
  },
  {
    id: "match-7",
    category: "Time",
    title: "Saturday evening",
    description: "A relaxed start after 5:30 pm",
    emoji: "🌙",
  },
];

function samplePlan(): DatePlan {
  return {
    id: "demo-plan",
    title: "A slow evening in Bhubaneswar",
    summary:
      "Sunset conversation, a creative little stop and an unhurried dinner—with enough breathing room to enjoy each other.",
    occasion: "Casual date",
    mood: ["Romantic", "Relaxing", "Meaningful"],
    city: "Bhubaneswar",
    country: "India",
    date: isoDay(4),
    startTime: "17:30",
    endTime: "21:15",
    budget: 2500,
    currency: "INR",
    estimatedTotal: 2100,
    status: "planned",
    budgetStatus: "within_budget",
    assumptions: [
      "Travel starts within central Bhubaneswar",
      "Confirm venue availability before leaving",
    ],
    itinerary: [
      {
        id: "stop-1",
        order: 1,
        startTime: "17:30",
        endTime: "18:20",
        title: "Golden-hour garden walk",
        category: "Outdoor",
        description:
          "Take a gentle walk and each share one thing you appreciated this week.",
        estimatedCost: 0,
        travelMinutes: 20,
        bookingRequired: false,
        mapQuery: "public garden Bhubaneswar",
        whatToCarry: ["Water", "Comfortable footwear"],
        backupOption: "Walk through a quiet indoor gallery or bookshop.",
      },
      {
        id: "stop-2",
        order: 2,
        startTime: "18:40",
        endTime: "19:25",
        title: "Make a tiny keepsake",
        category: "Creative",
        description:
          "Pick up two postcards and write a note for your future selves.",
        estimatedCost: 300,
        travelMinutes: 15,
        bookingRequired: false,
        mapQuery: "art stationery Bhubaneswar",
        whatToCarry: ["A pen you both like"],
        backupOption: "Write notes over tea using paper you already have.",
      },
      {
        id: "stop-3",
        order: 3,
        startTime: "19:40",
        endTime: "21:15",
        title: "Dinner, phones tucked away",
        category: "Food",
        description:
          "Choose a restaurant that supports your preferences. Demo suggestions are not represented as verified venues.",
        estimatedCost: 1800,
        travelMinutes: 0,
        bookingRequired: true,
        mapQuery: "restaurants near me",
        whatToCarry: ["Booking confirmation"],
        backupOption:
          "Order favourite dishes at home and set the table together.",
      },
    ],
    dressSuggestion: "Polished casual, with comfortable shoes for the walk.",
    giftSuggestion:
      "A printed photo or one handwritten promise for the month ahead.",
    romanticMessage:
      "No grand occasion needed—I’d choose an ordinary evening with you every time.",
    conversationPrompt:
      "What is one small ritual you would love us to make ours?",
    surpriseClue:
      "Wear something you can wander in; the first stop looks best in soft light.",
    checklist: [
      "Confirm dinner availability",
      "Check the weather",
      "Charge your phone",
      "Bring the postcard note",
    ],
    backupPlan:
      "Turn the evening into an at-home tasting menu, postcard exchange and favourite-film night.",
    safetyNotes: [
      "Use well-lit public routes",
      "Confirm dietary and accessibility needs directly with venues",
    ],
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
}

function initial(): Store {
  return {
    user: {
      id: "demo-user",
      email: "hello@example.com",
      displayName: "Aarav",
      city: "Bhubaneswar",
      country: "India",
      timezone: "Asia/Kolkata",
      emailVerified: true,
      hasCompletedOnboarding: true,
    },
    couple: {
      id: "demo-couple",
      name: "Our little corner",
      city: "Bhubaneswar",
      relationshipStartDate: "2022-09-18",
      partner: { displayName: "Mira", status: "joined" },
    },
    plans: [samplePlan()],
    matches: [],
    invitations: [],
    milestones: [
      {
        id: "mile-1",
        title: "Our anniversary",
        date: isoDay(38),
        recurrence: "yearly",
        reminderDays: [14],
        emailEnabled: true,
        inAppEnabled: true,
        note: "Book the evening before work gets busy.",
      },
      {
        id: "mile-2",
        title: "First trip together",
        date: isoDay(74),
        recurrence: "yearly",
        reminderDays: [7],
        emailEnabled: true,
        inAppEnabled: true,
      },
    ],
    memories: [
      {
        id: "memory-1",
        title: "Rain, chai & no plans",
        date: isoDay(-18),
        location: "Bhubaneswar",
        story:
          "The rain changed everything, and somehow made the evening better.",
        favouriteMoment: "Sharing the last pakora under one umbrella.",
        mood: ["Cosy", "Spontaneous"],
        photoUrls: [],
      },
    ],
    consents: [
      {
        kind: "terms_privacy",
        version: "2026-08-01",
        granted: true,
        grantedAt: new Date().toISOString(),
        revokedAt: null,
      },
      {
        kind: "ai_processing",
        version: "2026-08-01",
        granted: false,
        grantedAt: null,
        revokedAt: null,
      },
    ],
  };
}
function load() {
  try {
    const stored = JSON.parse(localStorage.getItem(KEY) ?? "") as Store;
    stored.consents ??= initial().consents;
    stored.memories = (stored.memories ?? []).map((memory) => ({
      ...memory,
      photoUrls: memory.photoUrls ?? [],
    }));
    return stored;
  } catch {
    return initial();
  }
}
function save(store: Store) {
  localStorage.setItem(KEY, JSON.stringify(store));
}
function routeId(url: string, base: string) {
  return url.match(new RegExp(`${base}/([^/]+)/?`))?.[1];
}
const wait = () => new Promise((resolve) => setTimeout(resolve, 180));

function generated(draft: PlanDraft): DatePlan {
  const plan = samplePlan();
  const budget = Number(draft.budget);
  const first = Number(draft.startTime.split(":")[0] ?? 17);
  const total = Math.round(budget * 0.84);
  return {
    ...plan,
    id: id(),
    couple: (draft as PlanDraft & { coupleId?: string }).coupleId ?? null,
    title: draft.surpriseMode
      ? `A secret ${draft.moods[0]?.toLowerCase() ?? "lovely"} escape`
      : `${draft.occasion} in ${draft.city}`,
    summary: `A thoughtful ${draft.durationHours}-hour plan shaped around ${draft.moods.slice(0, 2).join(" and ").toLowerCase() || "time together"}, with room to linger.`,
    occasion: draft.customOccasion || draft.occasion,
    mood: draft.moods,
    city: draft.city,
    country: draft.country,
    date: draft.date,
    startTime: draft.startTime,
    endTime: `${String((first + draft.durationHours) % 24).padStart(2, "0")}:${draft.startTime.split(":")[1] ?? "00"}`,
    budget,
    currency: draft.currency,
    estimatedTotal: total,
    itinerary: plan.itinerary.map((item, index) => ({
      ...item,
      id: id(),
      estimatedCost:
        index === 0
          ? Math.round(total * 0.1)
          : index === 1
            ? Math.round(total * 0.25)
            : Math.round(total * 0.65),
      mapQuery: `${draft.city} ${item.category}`,
    })),
    assumptions: [
      "Generic activities are used unless a supplied venue is verified",
      `Estimated total stays below ${draft.currency} ${budget.toLocaleString("en-IN")}`,
    ],
    safetyNotes: [
      draft.accessibility || "Confirm accessibility directly where needed",
      draft.allergies
        ? `Confirm allergy safety directly: ${draft.allergies}`
        : "Share travel details only with people you trust",
    ],
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
}

export async function demoRequest<T>(config: AxiosRequestConfig): Promise<T> {
  await wait();
  const store = load();
  const url = config.url ?? "";
  const method = (config.method ?? "GET").toUpperCase();
  const data = config.data as Record<string, unknown> | undefined;
  let out: unknown;
  if (url === "/users/me/" && method === "GET") {
    if (!store.user) throw new Error("Not signed in");
    out = store.user;
  } else if (url === "/auth/login/" || url === "/auth/register/") {
    if (url === "/auth/register/" && data?.termsPrivacyConsent !== true)
      throw new Error("Accept the terms and privacy policy to register.");
    store.user = {
      id: id(),
      email: String(data?.email),
      displayName: String(
        data?.displayName ?? String(data?.email).split("@")[0],
      ),
      city: "Bhubaneswar",
      country: "India",
      timezone: "Asia/Kolkata",
      emailVerified: true,
      hasCompletedOnboarding: url.includes("login"),
    };
    if (url === "/auth/register/") {
      store.consents = store.consents.filter(
        (record) => record.kind !== "terms_privacy",
      );
      store.consents.push({
        kind: "terms_privacy",
        version: "2026-08-01",
        granted: true,
        grantedAt: new Date().toISOString(),
        revokedAt: null,
      });
    }
    save(store);
    out = store.user;
  } else if (url === "/auth/logout/") {
    store.user = null;
    save(store);
  } else if (url === "/auth/forgot-password/") out = undefined;
  else if (url === "/auth/resend-verification/")
    out = { detail: "A fresh verification link has been sent." };
  else if (url === "/auth/verify-email/") {
    if (store.user) store.user.emailVerified = true;
    save(store);
    out = { detail: "Email verified." };
  } else if (url === "/auth/reset-password/")
    out = { detail: "Password reset." };
  else if (url === "/users/me/" && method === "PATCH") {
    if (!store.user) throw new Error("Not signed in");
    store.user = {
      ...store.user,
      ...data,
      hasCompletedOnboarding: true,
    } as User;
    save(store);
    out = store.user;
  } else if (url === "/users/me/consents/" && method === "GET") {
    out = { consents: store.consents };
  } else if (url === "/users/me/consents/" && method === "POST") {
    const granted = data?.granted === true;
    const existing = store.consents.find(
      (record) => record.kind === "ai_processing",
    );
    const next: ConsentRecord = {
      kind: "ai_processing",
      version: "2026-08-01",
      granted,
      grantedAt: granted
        ? new Date().toISOString()
        : (existing?.grantedAt ?? null),
      revokedAt: granted ? null : new Date().toISOString(),
    };
    store.consents = store.consents.filter(
      (record) => record.kind !== "ai_processing",
    );
    store.consents.push(next);
    save(store);
    out = { consents: store.consents };
  } else if (url === "/dashboard/")
    out = {
      couple: store.couple ?? undefined,
      nextPlan: store.plans.find((p) => p.status === "planned"),
      recentPlans: store.plans.slice(0, 3),
      upcomingMilestones: store.milestones.slice(0, 3),
      recentMemories: store.memories.slice(0, 3),
      pendingInvitations: store.invitations.filter(
        (i) => i.rsvpStatus === "pending",
      ).length,
      completedDates: store.plans.filter((p) => p.status === "completed")
        .length,
      matchStatus: store.matches.at(-1)
        ? { id: store.matches.at(-1)!.id, status: store.matches.at(-1)!.status }
        : null,
      aiUsage: { month: isoDay().slice(0, 7), successfulPlanCount: 1 },
      unreadNotificationCount: 2,
      subscription: "free",
    } satisfies DashboardData;
  else if (url === "/date-plans/" && method === "GET") out = store.plans;
  else if (url === "/date-plans/" && method === "POST") {
    const plan = {
      ...samplePlan(),
      ...(data as unknown as Partial<DatePlan>),
      id: id(),
      updatedAt: new Date().toISOString(),
    };
    store.plans.unshift(plan);
    save(store);
    out = plan;
  } else if (url === "/date-plans/generate/") {
    if (data?.aiProcessingConsent === true) {
      const consent = store.consents.find(
        (record) => record.kind === "ai_processing",
      );
      if (consent) {
        consent.granted = true;
        consent.grantedAt = new Date().toISOString();
        consent.revokedAt = null;
      }
    }
    const plan = generated(data as unknown as PlanDraft);
    store.plans.unshift(plan);
    save(store);
    out = plan;
  } else if (url.includes("/duplicate/")) {
    const plan = store.plans.find((p) => p.id === routeId(url, "/date-plans"));
    if (!plan) throw new Error("Plan not found");
    const copy = {
      ...plan,
      id: id(),
      title: `${plan.title} · copy`,
      status: "draft" as const,
    };
    store.plans.unshift(copy);
    save(store);
    out = copy;
  } else if (url.includes("/complete/")) {
    const plan = store.plans.find((p) => p.id === routeId(url, "/date-plans"));
    if (!plan) throw new Error("Plan not found");
    plan.status = "completed";
    save(store);
    out = plan;
  } else if (url.includes("/regenerate/")) {
    const plan = store.plans.find((p) => p.id === routeId(url, "/date-plans"));
    if (!plan) throw new Error("Plan not found");
    const item = plan.itinerary.find((i) => i.id === data?.itemId);
    if (item) {
      item.description +=
        " Fresh twist: each choose one small surprise without revealing it.";
    } else if (!plan.title.endsWith(" · refreshed")) {
      plan.title += " · refreshed";
    }
    save(store);
    out = plan;
  } else if (url.includes("/calendar/")) {
    out = new Blob(["BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n"], {
      type: "text/calendar",
    });
  } else if (url.startsWith("/date-plans/")) {
    const index = store.plans.findIndex(
      (p) => p.id === routeId(url, "/date-plans"),
    );
    if (index < 0) throw new Error("Plan not found");
    if (method === "GET") out = store.plans[index];
    if (method === "PUT") {
      store.plans[index] = data as unknown as DatePlan;
      save(store);
      out = store.plans[index];
    }
    if (method === "DELETE") {
      store.plans.splice(index, 1);
      save(store);
    }
  } else if (url === "/couples/" && method === "GET") {
    out = store.couple ? [store.couple] : [];
  } else if (url === "/couples/" && method === "POST") {
    store.couple = {
      id: id(),
      name: String(data?.name),
      city: String(data?.city),
      relationshipStartDate: data?.relationshipStartDate as string | undefined,
    };
    save(store);
    out = store.couple;
  } else if (url.startsWith("/couples/") && url.includes("/invite/")) {
    if (store.couple)
      store.couple.partner = {
        displayName: String(data?.email),
        status: "invited",
      };
    save(store);
  } else if (url === "/couples/invitations/accept/") {
    out = store.couple ?? { id: id(), name: "Our little corner" };
  } else if (url.startsWith("/couples/") && url.includes("/leave/")) {
    store.couple = null;
    save(store);
  } else if (url === "/match-sessions/") {
    const session: MatchSession = {
      id: id(),
      status: "open",
      demo: true,
      mySubmitted: false,
      partnerName: store.couple?.partner?.displayName ?? "Demo partner",
      options,
      responses: {},
      mutualMatches: [],
      progress: 0,
    };
    store.matches.push(session);
    save(store);
    out = session;
  } else if (url.startsWith("/match-sessions/")) {
    const session = store.matches.find(
      (s) => s.id === routeId(url, "/match-sessions"),
    );
    if (!session) throw new Error("Match not found");
    if (url.includes("/options/")) {
      out = session.options.map((option) => ({
        ...option,
        label: option.label ?? option.title,
        value: option.value ?? option.description,
        myResponse: session.responses[option.id] ?? null,
      }));
    } else if (url.includes("/respond/")) {
      session.responses[String(data?.optionId)] = data?.choice as MatchChoice;
      session.progress = Object.keys(session.responses).length;
      save(store);
      out = { option: data?.optionId, choice: data?.choice };
    } else if (url.includes("/submit/")) {
      session.mySubmitted = true;
      session.status = "revealed";
      session.mutualMatches = session.options.filter(
        (option, index) =>
          ["like", "maybe"].includes(session.responses[option.id] ?? "") &&
          index % 3 !== 1,
      );
      save(store);
      out = { status: session.status, ready: true, detail: "Ready to reveal." };
    } else if (url.includes("/results/")) {
      const grouped: Record<string, Array<{ id: string; label: string }>> = {};
      session.mutualMatches.forEach((option) => {
        grouped[option.category] ??= [];
        grouped[option.category]!.push({
          id: option.id,
          label: option.label ?? option.title ?? "Shared match",
        });
      });
      out = {
        mutualMatchCount: session.mutualMatches.length,
        matches: grouped,
        compatibleBudget: [],
        compatibleAvailability: [],
      };
    } else if (url.includes("/generate-plan/")) {
      if (data?.aiProcessingConsent === true) {
        const consent = store.consents.find(
          (record) => record.kind === "ai_processing",
        );
        if (consent) {
          consent.granted = true;
          consent.grantedAt = new Date().toISOString();
          consent.revokedAt = null;
        }
      }
      const plan = {
        ...samplePlan(),
        id: id(),
        occasion: String(data?.occasion ?? "Casual date"),
        city: String(data?.city ?? "Bhubaneswar"),
        country: String(data?.country ?? "India"),
        date: String(data?.date ?? isoDay(2)),
        startTime: String(data?.startTime ?? "17:30"),
        budget: Number(data?.totalBudget ?? 2000),
      };
      store.plans.unshift(plan);
      save(store);
      out = plan;
    } else out = session;
  } else if (url === "/surprise-invitations/" && method === "GET")
    out = store.invitations;
  else if (url === "/surprise-invitations/" && method === "POST") {
    const invite: SurpriseInvitation = {
      ...(data as unknown as Omit<
        SurpriseInvitation,
        "id" | "token" | "rsvpStatus" | "revoked"
      >),
      id: id(),
      token: `demo-${id().replaceAll("-", "")}`,
      rsvpStatus: "pending",
      revoked: false,
    };
    store.invitations.unshift(invite);
    save(store);
    out = invite;
  } else if (url.startsWith("/public/invitations/")) {
    if (url.includes("/calendar/")) {
      out = new Blob(["BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n"], {
        type: "text/calendar",
      });
      return out as T;
    }
    const token = routeId(url, "/public/invitations");
    const invite = store.invitations.find((i) => i.token === token) ?? {
      id: "preview",
      token: token ?? "preview",
      recipientName: "Someone special",
      senderName: "Your favourite person",
      occasion: "A little surprise",
      date: isoDay(5),
      time: "18:30",
      dressCode: "Wear something that feels like you",
      whatToBring: "Just your curiosity",
      romanticMessage:
        "I saved a little piece of the week for us. Will you come?",
      clues: ["It begins before sunset", "Comfortable shoes will help"],
      theme: "classic-romance" as const,
      requiresPin: false,
      showLocation: false,
      showItinerary: false,
      rsvpStatus: "pending" as const,
      revoked: false,
    };
    if (url.includes("/rsvp/")) {
      invite.rsvpStatus = data?.status as SurpriseInvitation["rsvpStatus"];
      save(store);
    }
    out = invite;
  } else if (
    url.startsWith("/surprise-invitations/") &&
    (method === "DELETE" || url.includes("/revoke/"))
  ) {
    const invite = store.invitations.find(
      (i) => i.id === routeId(url, "/surprise-invitations"),
    );
    if (invite) invite.revoked = true;
    save(store);
  } else if (url === "/milestones/" && method === "GET") out = store.milestones;
  else if (url === "/milestones/" && method === "POST") {
    const item = { ...(data as unknown as Omit<Milestone, "id">), id: id() };
    store.milestones.unshift(item);
    save(store);
    out = item;
  } else if (url.startsWith("/milestones/") && method === "DELETE") {
    store.milestones = store.milestones.filter(
      (m) => m.id !== routeId(url, "/milestones"),
    );
    save(store);
  } else if (url === "/memories/" && method === "GET") out = store.memories;
  else if (url === "/memories/" && method === "POST") {
    const item: Memory = {
      ...(data as unknown as Omit<Memory, "id" | "photoUrls" | "coverUrl">),
      id: id(),
      photoUrls: [],
    };
    store.memories.unshift(item);
    save(store);
    out = item;
  } else if (url === "/memory-images/" && method === "POST") {
    out = { id: id(), downloadUrl: "" };
  } else if (url.startsWith("/memories/")) {
    const memoryId = routeId(url, "/memories");
    if (method === "DELETE") {
      store.memories = store.memories.filter((m) => m.id !== memoryId);
      save(store);
    } else {
      const memory = store.memories.find((m) => m.id === memoryId);
      if (memory && (method === "PATCH" || method === "PUT")) {
        Object.assign(memory, data);
        save(store);
      }
      out = memory;
    }
  } else if (url === "/users/preferences/" && method === "GET") out = [];
  else if (url === "/users/preferences/") out = data;
  else if (url === "/subscriptions/plans/")
    out = [
      {
        id: "free",
        name: "Free",
        description: "The essentials for thoughtful planning.",
        price: { amountSubunits: 0, currency: "INR" },
        billingPeriod: "free",
        features: ["Three AI plans each month", "Private matching"],
        available: true,
      },
      {
        id: "premium",
        name: "Premium",
        description: "More planning and expanded memories.",
        price: { amountSubunits: 29900, currency: "INR" },
        billingPeriod: "30_days",
        features: ["Fair-use AI planning", "Premium invitation themes"],
        available: true,
      },
      {
        id: "founding_lifetime",
        name: "Founding Lifetime",
        description: "One payment for lifetime Premium access.",
        price: { amountSubunits: 499900, currency: "INR" },
        billingPeriod: "lifetime",
        features: ["Lifetime Premium access", "Founding member status"],
        available: true,
      },
    ];
  else if (url === "/subscriptions/current/")
    out = { id: "demo-subscription", plan: "free", status: "active" };
  else if (url === "/subscriptions/checkout/")
    out = {
      paymentOrder: {
        id: id(),
        plan: data?.plan,
        amountSubunits: 29900,
        currency: "INR",
        provider: "mock",
        status: "paid",
      },
      checkout: null,
      subscription: {
        id: "demo-subscription",
        plan: data?.plan,
        status: "active",
      },
    };
  else if (url === "/subscriptions/verify/")
    out = {
      paymentOrder: {},
      subscription: {
        id: "demo-subscription",
        plan: "premium",
        status: "active",
      },
    };
  else if (url === "/public/contact/")
    out = { detail: "Thanks—your message has been received." };
  else if (url === "/users/me/export/")
    out = new Blob([JSON.stringify(store, null, 2)], {
      type: "application/json",
    });
  else if (url === "/users/me/" && method === "DELETE")
    localStorage.removeItem(KEY);
  else throw new Error(`Demo route not implemented: ${method} ${url}`);
  return out as T;
}
