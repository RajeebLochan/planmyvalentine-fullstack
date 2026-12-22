export interface User {
  id: string;
  email: string;
  displayName: string;
  city: string;
  country: string;
  timezone: string;
  emailVerified: boolean;
  hasCompletedOnboarding: boolean;
  notificationPreferences?: Record<string, boolean>;
  avatarUrl?: string;
}
export interface ConsentRecord {
  kind: "terms_privacy" | "ai_processing";
  version: string;
  granted: boolean;
  grantedAt?: string | null;
  revokedAt?: string | null;
}
export interface Couple {
  id: string;
  name: string;
  city: string;
  relationshipStartDate?: string;
  memberships?: Array<{
    id: string;
    role: "owner" | "member";
    joinStatus: string;
    user: { id: string; displayName: string; avatarUrl?: string };
  }>;
  partner?: { displayName: string; status: "joined" | "invited" };
}
export type PlanStatus = "draft" | "planned" | "completed";
export interface ItineraryItem {
  id: string;
  order: number;
  startTime: string;
  endTime: string;
  title: string;
  category: string;
  description: string;
  estimatedCost: number;
  actualCost?: number | null;
  travelMinutes: number;
  bookingRequired: boolean;
  mapQuery: string;
  whatToCarry: string[];
  backupOption: string;
}
export interface DatePlan {
  id: string;
  couple?: string | null;
  title: string;
  summary: string;
  occasion: string;
  mood: string[];
  city: string;
  country: string;
  area?: string;
  date: string;
  startTime: string;
  endTime: string;
  budget: number;
  currency: string;
  estimatedTotal: number;
  actualTotal?: number | null;
  status: PlanStatus;
  budgetStatus: "within_budget" | "over_budget";
  assumptions: string[];
  itinerary: ItineraryItem[];
  dressSuggestion: string;
  giftSuggestion: string;
  romanticMessage: string;
  conversationPrompt: string;
  surpriseClue: string;
  checklist: string[];
  backupPlan: string;
  weatherIndependentAlternative?: string;
  safetyNotes: string[];
  createdAt: string;
  updatedAt: string;
}
export interface MatchPlanInput {
  occasion: string;
  country: string;
  city: string;
  date: string;
  startTime: string;
  durationMinutes: number;
  totalBudget: number;
  currency: string;
}
export interface PlanDraft {
  occasion: string;
  customOccasion: string;
  country: string;
  city: string;
  locality: string;
  startLocation: string;
  radiusKm: number;
  setting: "outside" | "home" | "online";
  date: string;
  startTime: string;
  durationHours: number;
  timing: "fixed" | "flexible";
  dayPart: string;
  budget: number;
  currency: string;
  transportIncluded: boolean;
  spendingLevel: string;
  moods: string[];
  interests: string[];
  foodPreferences: string;
  diet: string;
  allergies: string;
  avoid: string;
  accessibility: string;
  transportMode: string;
  environment: string;
  alcoholFree: boolean;
  privacy: string;
  surpriseMode: boolean;
  notes: string;
}
export interface MatchOption {
  id: string;
  category: string;
  label?: string;
  value?: string;
  order?: number;
  myResponse?: MatchChoice | null;
  title?: string;
  description?: string;
  emoji?: string;
}
export type MatchChoice = "like" | "dislike" | "maybe" | "skip";
export interface MatchSession {
  id: string;
  couple?: string;
  status: "open" | "revealed" | "closed" | "active" | "waiting" | "complete";
  demo?: boolean;
  myResponseCount?: number;
  mySubmitted?: boolean;
  expiresAt?: string;
  partnerName: string;
  options: MatchOption[];
  responses: Record<string, MatchChoice>;
  mutualMatches: MatchOption[];
  progress: number;
}
export interface MatchResults {
  mutualMatchCount: number;
  matches: Record<string, Array<{ id: string; label: string; value?: string }>>;
  compatibleBudget: Array<{ id: string; label: string }>;
  compatibleAvailability: Array<{ id: string; label: string }>;
}
export interface SurpriseInvitation {
  id: string;
  token?: string;
  publicUrl?: string;
  planId?: string;
  datePlan?: string;
  visibleFields?: string[];
  recipientName?: string;
  senderName?: string;
  occasion?: string;
  date?: string;
  time?: string;
  startTime?: string;
  endTime?: string;
  dressCode?: string;
  whatToBring?: string;
  meetingLocation?: string;
  romanticMessage?: string;
  clues?: string[];
  theme:
    | "classic-romance"
    | "minimal"
    | "sunset"
    | "midnight"
    | "floral"
    | "adventure";
  revealAt?: string;
  expiresAt?: string;
  revealed?: boolean;
  countdownTo?: string;
  calendarUrl?: string;
  itinerary?: Array<{
    order: number;
    title: string;
    category: string;
    description: string;
    startTime?: string;
    endTime?: string;
    mapQuery?: string;
  }>;
  hasPin?: boolean;
  requiresPin?: boolean;
  showLocation?: boolean;
  showItinerary?: boolean;
  rsvpStatus: "pending" | "yes" | "maybe" | "no";
  revoked?: boolean;
  revokedAt?: string | null;
}
export interface Milestone {
  id: string;
  couple?: string | null;
  title: string;
  occasion?: string;
  date: string;
  recurrence: "none" | "yearly";
  reminderDays: number[];
  note?: string;
  customReminderAt?: string | null;
  emailEnabled?: boolean;
  inAppEnabled?: boolean;
  active?: boolean;
}
export interface Memory {
  id: string;
  couple?: string | null;
  datePlan?: string | null;
  title: string;
  date: string;
  location: string;
  story: string;
  favouriteMoment: string;
  mood: string[];
  rating?: number | null;
  totalAmountSpent?: number | null;
  currency?: string;
  tags?: string[];
  wouldDoAgain?: boolean | null;
  coverUrl?: string;
  photoUrls: string[];
  privateNote?: string;
}
export interface DashboardData {
  couple?: Couple;
  nextPlan?: DatePlan;
  recentPlans: DatePlan[];
  upcomingMilestones: Milestone[];
  recentMemories: Memory[];
  pendingInvitations: number;
  completedDates: number;
  matchStatus?: { id: string; status: string } | null;
  aiUsage?: { month: string; successfulPlanCount: number };
  unreadNotificationCount?: number;
  subscription?: string;
}
export interface SubscriptionPlan {
  id: "free" | "premium" | "founding_lifetime" | string;
  name: string;
  description: string;
  price: { amountSubunits: number; currency: string };
  billingPeriod: string;
  features: string[];
  available: boolean;
}
export interface SubscriptionStatus {
  id: string;
  plan: string;
  status: string;
  billingPeriodStart?: string | null;
  billingPeriodEnd?: string | null;
  entitlementActive?: boolean;
}
export interface PaymentOrder {
  id: string;
  plan: string;
  amountSubunits: number;
  currency: string;
  provider: string;
  status: string;
}
export interface CheckoutResponse {
  paymentOrder: PaymentOrder;
  checkout: null | {
    keyId: string;
    orderId: string;
    amountSubunits: number;
    currency: string;
    name: string;
    description: string;
    prefill: { name: string; email: string };
  };
  subscription: SubscriptionStatus;
}
