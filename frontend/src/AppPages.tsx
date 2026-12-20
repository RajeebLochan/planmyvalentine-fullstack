import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { differenceInCalendarDays, format, parseISO } from "date-fns";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  CalendarDays,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  Gift,
  Heart,
  HeartHandshake,
  IndianRupee,
  Link2,
  LockKeyhole,
  MapPin,
  MoreHorizontal,
  Plus,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  UserPlus,
  WandSparkles,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, apiErrorCode, errorMessage } from "./api";
import {
  Badge,
  Button,
  Card,
  ChoiceChip,
  EmptyState,
  ErrorState,
  Field,
  LoadingSkeleton,
  Modal,
  PageHeader,
  PhotoUploader,
  Seo,
  Select,
  StatusBanner,
  TextArea,
  Toggle,
  cn,
  useAuth,
} from "./components";
import type {
  DatePlan,
  ItineraryItem,
  MatchChoice,
  Memory,
  Milestone,
  PlanDraft,
  SurpriseInvitation,
} from "./types";

const occasions = [
  "Casual date",
  "First date",
  "Anniversary",
  "Birthday",
  "Valentine’s Day",
  "Proposal",
  "Surprise",
  "Reconnecting",
  "Long-distance date",
  "At-home date",
  "Custom occasion",
];
const moods = [
  "Romantic",
  "Fun",
  "Relaxing",
  "Adventurous",
  "Foodie",
  "Creative",
  "Outdoor",
  "Cultural",
  "Private",
  "Luxurious",
  "Spontaneous",
  "Nostalgic",
  "Meaningful",
  "Playful",
];
const interests = [
  "Foodie",
  "Art",
  "Music",
  "Nature",
  "Games",
  "Books",
  "Wellness",
  "Travel",
  "Photography",
  "Cooking",
];
const money = (amount: number, currency = "INR") =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(amount);
const invitationUrl = (invite: SurpriseInvitation) =>
  invite.publicUrl ||
  (invite.token ? `${location.origin}/invite/${invite.token}` : "");
const PARTNER_INVITATION_KEY = "pmv-partner-invitation";
const tomorrow = () => {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  return date.toISOString().slice(0, 10);
};

export function OnboardingPage() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const [partnerToken, setPartnerToken] = useState(() => {
    const fromHash = new URLSearchParams(window.location.hash.slice(1)).get(
      "partner_invitation",
    );
    if (fromHash) sessionStorage.setItem(PARTNER_INVITATION_KEY, fromHash);
    return fromHash ?? sessionStorage.getItem(PARTNER_INVITATION_KEY) ?? "";
  });
  useEffect(() => {
    if (partnerToken)
      window.history.replaceState(
        null,
        "",
        `${window.location.pathname}${window.location.search}`,
      );
  }, [partnerToken]);
  const acceptPartner = useMutation({
    mutationFn: () => api.couples.acceptInvitation(partnerToken),
    onSuccess: () => {
      sessionStorage.removeItem(PARTNER_INVITATION_KEY);
      navigate("/app", { replace: true });
    },
    onError: (error) => {
      if (
        [
          "invitation_expired",
          "invitation_revoked",
          "invalid_invitation",
        ].includes(apiErrorCode(error) ?? "")
      )
        sessionStorage.removeItem(PARTNER_INVITATION_KEY);
    },
  });
  const [step, setStep] = useState(0);
  const [data, setData] = useState(() => {
    try {
      return JSON.parse(
        sessionStorage.getItem("pmv-onboarding") ?? "",
      ) as Record<string, string | string[]>;
    } catch {
      return {
        displayName: user?.displayName ?? "",
        city: "Bhubaneswar",
        country: "India",
        status: "Dating",
        startDate: "",
        mode: "alone",
        partnerEmail: "",
        interests: [],
        preferences: [],
      };
    }
  });
  useEffect(
    () => sessionStorage.setItem("pmv-onboarding", JSON.stringify(data)),
    [data],
  );
  const update = (key: string, value: string | string[]) =>
    setData((current) => ({ ...current, [key]: value }));
  const toggle = (key: string, value: string) => {
    const values = (data[key] as string[]) ?? [];
    update(
      key,
      values.includes(value)
        ? values.filter((entry) => entry !== value)
        : [...values, value],
    );
  };
  const mutation = useMutation({
    mutationFn: async () => {
      let coupleId: string | undefined;
      if (data.mode === "couple") {
        if (data.partnerEmail && !user?.emailVerified)
          throw new Error(
            "Verify your email before inviting a partner. Your onboarding answers are saved in this tab.",
          );
        const existing = (await api.couples.list())[0];
        const couple =
          existing ??
          (await api.couples.create({
            name: "Our little corner",
            city: String(data.city),
            relationshipStartDate: String(data.startDate) || undefined,
          }));
        coupleId = couple.id;
        if (data.partnerEmail)
          await api.couples.invite(couple.id, String(data.partnerEmail));
      }
      const next = await api.auth.onboard({
        displayName: data.displayName,
        city: data.city,
        country: data.country,
        relationshipStatus: data.status,
        relationshipStartDate: data.startDate || null,
      });
      await api.preferences.update({
        couple: coupleId,
        interests: data.interests,
        preferredDateMoods: data.preferences,
        visibility: "private",
      });
      return next;
    },
    onSuccess: (next) => {
      sessionStorage.removeItem("pmv-onboarding");
      setUser(next);
      navigate("/app/plans/new");
    },
  });
  const screens = [
    <div className="grid gap-4" key="about">
      <Field
        label="What should we call you?"
        value={String(data.displayName ?? "")}
        onChange={(e) => update("displayName", e.target.value)}
      />
      <Select
        label="Your city"
        value={String(data.city)}
        onChange={(e) => update("city", e.target.value)}
      >
        <option>Bhubaneswar</option>
        <option>Delhi</option>
        <option>Mumbai</option>
        <option>Bengaluru</option>
        <option>Other</option>
      </Select>
      <Field
        label="Country"
        value={String(data.country)}
        onChange={(e) => update("country", e.target.value)}
      />
    </div>,
    <div className="grid gap-4" key="story">
      <Select
        label="Where are you in your story?"
        value={String(data.status)}
        onChange={(e) => update("status", e.target.value)}
      >
        <option>Dating</option>
        <option>Committed relationship</option>
        <option>Engaged</option>
        <option>Married</option>
        <option>It’s personal</option>
      </Select>
      <Field
        type="date"
        label="Relationship start date (optional)"
        value={String(data.startDate)}
        onChange={(e) => update("startDate", e.target.value)}
      />
    </div>,
    <div key="space">
      <p className="label">How would you like to begin?</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {[
          ["alone", "Plan on my own", "Invite a partner later"],
          ["couple", "Create a couple space", "Send a private invitation"],
        ].map(([value, title, text]) => (
          <button
            key={value}
            onClick={() => update("mode", value ?? "alone")}
            className={cn(
              "rounded-3xl border p-5 text-left",
              data.mode === value
                ? "border-wine bg-blush/35"
                : "border-plum/10 bg-white",
            )}
          >
            <HeartHandshake className="size-6 text-wine" />
            <span className="mt-4 block font-display text-xl text-plum">
              {title}
            </span>
            <span className="mt-1 block text-sm text-ink/55">{text}</span>
          </button>
        ))}
      </div>
      {data.mode === "couple" ? (
        <div className="mt-4">
          <Field
            label="Partner’s email (optional)"
            type="email"
            value={String(data.partnerEmail)}
            onChange={(e) => update("partnerEmail", e.target.value)}
            hint="They’ll get a secure, expiring invitation."
          />
          {data.partnerEmail && !user?.emailVerified ? (
            <p className="mt-2 text-sm text-wine" role="status">
              Check the verification email we sent before continuing. Your
              answers will remain saved here.
            </p>
          ) : null}
        </div>
      ) : null}
    </div>,
    <div key="interests">
      <p className="label">What lights you up?</p>
      <div className="flex flex-wrap gap-2">
        {interests.map((item) => (
          <ChoiceChip
            key={item}
            selected={(data.interests as string[]).includes(item)}
            onClick={() => toggle("interests", item)}
          >
            {item}
          </ChoiceChip>
        ))}
      </div>
      <p className="label mt-7">What should plans feel like?</p>
      <div className="flex flex-wrap gap-2">
        {moods.slice(0, 8).map((item) => (
          <ChoiceChip
            key={item}
            selected={(data.preferences as string[]).includes(item)}
            onClick={() => toggle("preferences", item)}
          >
            {item}
          </ChoiceChip>
        ))}
      </div>
    </div>,
    <div className="text-center" key="ready">
      <span className="mx-auto grid size-16 place-items-center rounded-3xl bg-wine text-white">
        <WandSparkles />
      </span>
      <h2 className="mt-5 font-display text-3xl">
        Ready for the first little adventure?
      </h2>
      <p className="mx-auto mt-3 max-w-sm muted">
        We’ll carry these preferences into the planner. You can change them any
        time.
      </p>
    </div>,
  ];
  if (partnerToken)
    return (
      <main className="surface-grid grid min-h-screen place-items-center p-5">
        <Seo
          title="Join your couple space"
          description="Accept a secure partner invitation."
          noIndex
        />
        <Card className="w-full max-w-lg text-center">
          <span className="mx-auto grid size-16 place-items-center rounded-3xl bg-wine text-white">
            <UserPlus />
          </span>
          <h1 className="page-title mt-5">
            You’ve been invited into a shared space.
          </h1>
          <p className="mt-3 muted">
            Joining gives both partners equal control. Private match responses
            and private memory notes remain yours alone.
          </p>
          {!user?.emailVerified ? (
            <StatusBanner message="Verify your email first, then return here. This invitation will stay saved in this tab." />
          ) : null}
          {acceptPartner.isError ? (
            <ErrorState message={errorMessage(acceptPartner.error)} />
          ) : null}
          <Button
            className="mt-6 w-full"
            disabled={!user?.emailVerified}
            loading={acceptPartner.isPending}
            onClick={() => acceptPartner.mutate()}
          >
            Accept invitation
          </Button>
          <Button
            variant="ghost"
            className="mt-2"
            onClick={() => {
              sessionStorage.removeItem(PARTNER_INVITATION_KEY);
              setPartnerToken("");
            }}
          >
            Decline invitation
          </Button>
        </Card>
      </main>
    );
  return (
    <>
      <Seo
        title="Welcome"
        description="Set up your private PlanMyValentine space."
        noIndex
      />
      <main className="surface-grid min-h-screen px-4 py-8">
        <div className="mx-auto max-w-2xl">
          <Link to="/" className="font-bold text-plum">
            ♡ PlanMyValentine
          </Link>
          <div
            className="mt-8 flex gap-1.5"
            aria-label={`Onboarding step ${step + 1} of ${screens.length}`}
          >
            {screens.map((_, index) => (
              <span
                key={index}
                className={cn(
                  "h-1.5 flex-1 rounded-full",
                  index <= step ? "bg-wine" : "bg-plum/10",
                )}
              />
            ))}
          </div>
          <Card className="mt-5 p-6 sm:p-9">
            <p className="eyebrow">
              Step {step + 1} of {screens.length}
            </p>
            <h1 className="page-title">
              {
                [
                  "Let’s start with you.",
                  "A little context helps.",
                  "Your space, your pace.",
                  "Make it feel like you.",
                  "Everything is ready.",
                ][step]
              }
            </h1>
            <div className="mt-7">{screens[step]}</div>
            {mutation.isError ? (
              <p className="field-error mt-5">{errorMessage(mutation.error)}</p>
            ) : null}
            <div className="mt-8 flex justify-between">
              <Button
                variant="ghost"
                disabled={step === 0}
                onClick={() => setStep(step - 1)}
              >
                <ArrowLeft className="size-4" />
                Back
              </Button>
              {step < screens.length - 1 ? (
                <Button
                  onClick={() => setStep(step + 1)}
                  disabled={step === 0 && !data.displayName}
                >
                  Continue <ArrowRight className="size-4" />
                </Button>
              ) : (
                <Button
                  loading={mutation.isPending}
                  onClick={() => mutation.mutate()}
                >
                  Plan our first date <Sparkles className="size-4" />
                </Button>
              )}
            </div>
          </Card>
          <p className="mt-4 text-center text-xs text-ink/45">
            Saved on this device as you go.
          </p>
        </div>
      </main>
    </>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const query = useQuery({
    queryKey: ["dashboard"],
    queryFn: ({ signal }) => api.dashboard(signal),
  });
  if (query.isLoading) return <LoadingSkeleton />;
  if (query.isError)
    return (
      <ErrorState
        message={errorMessage(query.error)}
        onRetry={() => query.refetch()}
      />
    );
  const data = query.data;
  const membershipPartner = data?.couple?.memberships?.find(
    (membership) => membership.user.id !== user?.id,
  )?.user;
  const partnerName =
    membershipPartner?.displayName ?? data?.couple?.partner?.displayName;
  return (
    <>
      <Seo
        title="Your space"
        description="Your private date-planning dashboard."
        noIndex
      />
      <PageHeader
        eyebrow="Your little corner"
        title={`Good ${new Date().getHours() < 12 ? "morning" : new Date().getHours() < 18 ? "afternoon" : "evening"}, ${user?.displayName}.`}
        description={
          partnerName
            ? `You and ${partnerName} have something lovely in the works.`
            : "A little intention can turn an ordinary week into something worth keeping."
        }
        action={
          <Link to="/app/plans/new" className="btn-primary">
            <Plus className="size-4" />
            Plan a date
          </Link>
        }
      />
      <div className="grid gap-5 lg:grid-cols-[1.35fr_.65fr]">
        {data?.nextPlan ? (
          <Card className="relative overflow-hidden bg-plum text-white">
            <div className="absolute -right-20 -top-20 size-60 rounded-full bg-coral/20 blur-2xl" />
            <Badge tone="inverse">
              Next up · {format(parseISO(data.nextPlan.date), "d MMM")}
            </Badge>
            <h2 className="relative mt-5 font-display text-3xl text-white">
              {data.nextPlan.title}
            </h2>
            <p className="relative mt-2 max-w-xl text-sm leading-relaxed text-white/65">
              {data.nextPlan.summary}
            </p>
            <div className="relative mt-6 flex flex-wrap gap-4 text-sm">
              <span className="flex items-center gap-2">
                <Clock className="size-4 text-coral" />
                {data.nextPlan.startTime}
              </span>
              <span className="flex items-center gap-2">
                <MapPin className="size-4 text-coral" />
                {data.nextPlan.city}
              </span>
              <span className="flex items-center gap-2">
                <IndianRupee className="size-4 text-coral" />
                {money(data.nextPlan.estimatedTotal)}
              </span>
            </div>
            <Link
              to={`/app/plans/${data.nextPlan.id}`}
              className="btn mt-7 bg-coral text-plum"
            >
              Open the plan <ArrowRight className="size-4" />
            </Link>
          </Card>
        ) : (
          <EmptyState
            title="Nothing planned yet"
            description="Your first plan can start with one free evening."
            action={
              <Link to="/app/plans/new" className="btn-primary">
                Start planning
              </Link>
            }
          />
        )}
        <Card>
          <p className="eyebrow">Together</p>
          <h2 className="font-display text-2xl">
            {partnerName ? `${partnerName} is here` : "Invite when ready"}
          </h2>
          <p className="mt-2 muted">
            {partnerName
              ? "Both of you have equal control of this shared space."
              : "Planning alone works beautifully too."}
          </p>
          <Link to="/app/match" className="btn-secondary mt-5 w-full">
            <HeartHandshake className="size-4" />
            Start a private match
          </Link>
        </Card>
      </div>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          label="Completed dates"
          value={data?.completedDates ?? 0}
          icon={<CheckCircle2 />}
        />
        <Stat
          label="Upcoming moments"
          value={data?.upcomingMilestones.length ?? 0}
          icon={<Gift />}
        />
        <Stat
          label="Pending partner invites"
          value={data?.pendingInvitations ?? 0}
          icon={<UserPlus />}
        />
        <Stat
          label="AI plans this month"
          value={data?.aiUsage?.successfulPlanCount ?? 0}
          icon={<WandSparkles />}
        />
      </div>
      <Card className="mt-5 grid gap-4 sm:grid-cols-3">
        <div>
          <p className="eyebrow">Private match</p>
          <Link
            to={
              data?.matchStatus
                ? `/app/match/${data.matchStatus.id}`
                : "/app/match"
            }
            className="mt-2 block font-semibold text-wine"
          >
            {data?.matchStatus
              ? `Resume ${data.matchStatus.status.replaceAll("_", " ")}`
              : "Start a new match"}
          </Link>
        </div>
        <div>
          <p className="eyebrow">Subscription</p>
          <Link
            to="/app/subscription"
            className="mt-2 block font-semibold capitalize text-wine"
          >
            {(data?.subscription ?? "free").replaceAll("_", " ")}
          </Link>
        </div>
        <div>
          <p className="eyebrow">Notifications</p>
          <p className="mt-2 font-semibold text-plum">
            {data?.unreadNotificationCount ?? 0} unread
          </p>
        </div>
      </Card>
      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <section>
          <h2 className="section-title">Coming up</h2>
          <div className="mt-4 space-y-3">
            {data?.upcomingMilestones.map((item) => (
              <Card key={item.id} className="flex items-center gap-4 p-4">
                <span className="grid size-11 place-items-center rounded-2xl bg-blush text-wine">
                  <CalendarDays className="size-5" />
                </span>
                <div>
                  <p className="font-semibold text-plum">{item.title}</p>
                  <p className="text-xs text-ink/50">
                    {format(parseISO(item.date), "d MMMM")} · reminder{" "}
                    {item.reminderDays} days before
                  </p>
                </div>
              </Card>
            ))}
          </div>
        </section>
        <section>
          <h2 className="section-title">Recently remembered</h2>
          <div className="mt-4 space-y-3">
            {data?.recentMemories.map((memory) => (
              <Link
                to={`/app/memories/${memory.id}`}
                key={memory.id}
                className="block rounded-3xl border border-plum/10 bg-white p-4 shadow-soft"
              >
                <p className="font-display text-xl text-plum">{memory.title}</p>
                <p className="mt-1 text-xs text-ink/50">
                  {format(parseISO(memory.date), "d MMM yyyy")} ·{" "}
                  {memory.location}
                </p>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </>
  );
}
function Stat({
  label,
  value,
  icon,
}: {
  label: string;
  value: number;
  icon: ReactNode;
}) {
  return (
    <Card className="flex items-center gap-4 p-4">
      <span className="grid size-11 place-items-center rounded-2xl bg-blush text-wine">
        {icon}
      </span>
      <div>
        <p className="font-display text-2xl text-plum">{value}</p>
        <p className="text-xs text-ink/50">{label}</p>
      </div>
    </Card>
  );
}

export function PlansPage() {
  const query = useQuery({
    queryKey: ["plans"],
    queryFn: ({ signal }) => api.plans.list(signal),
  });
  const [filter, setFilter] = useState("all");
  if (query.isLoading) return <LoadingSkeleton />;
  if (query.isError) return <ErrorState message={errorMessage(query.error)} />;
  const plans =
    query.data?.filter((p) => filter === "all" || p.status === filter) ?? [];
  return (
    <>
      <Seo
        title="Date plans"
        description="Your saved, upcoming and completed date plans."
        noIndex
      />
      <PageHeader
        eyebrow="Your plans"
        title="Moments worth making time for."
        description="Every plan stays editable—from the first spark to the last stop."
        action={
          <Link to="/app/plans/new" className="btn-primary">
            <Plus className="size-4" />
            New plan
          </Link>
        }
      />
      <div className="mb-6 flex gap-2 overflow-x-auto pb-1">
        {["all", "planned", "draft", "completed"].map((item) => (
          <ChoiceChip
            key={item}
            selected={filter === item}
            onClick={() => setFilter(item)}
          >
            {item[0]?.toUpperCase() + item.slice(1)}
          </ChoiceChip>
        ))}
      </div>
      {plans.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {plans.map((plan) => (
            <Link
              to={`/app/plans/${plan.id}`}
              key={plan.id}
              className="card group block"
            >
              <div className="flex justify-between">
                <Badge tone={plan.status === "completed" ? "success" : "coral"}>
                  {plan.status}
                </Badge>
                <MoreHorizontal className="size-5 text-ink/35" />
              </div>
              <h2 className="mt-5 font-display text-2xl group-hover:text-wine">
                {plan.title}
              </h2>
              <p className="mt-2 line-clamp-2 muted">{plan.summary}</p>
              <div className="mt-5 flex flex-wrap gap-3 text-xs font-semibold text-ink/55">
                <span>{format(parseISO(plan.date), "d MMM")}</span>
                <span>·</span>
                <span>{plan.city}</span>
                <span>·</span>
                <span>{money(plan.estimatedTotal, plan.currency)}</span>
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No plans here yet"
          description="Pick an occasion—or none at all—and we’ll make the first draft together."
          action={
            <Link to="/app/plans/new" className="btn-primary">
              Create a plan
            </Link>
          }
        />
      )}
    </>
  );
}

const blankDraft: PlanDraft = {
  occasion: "Casual date",
  customOccasion: "",
  country: "India",
  city: "Bhubaneswar",
  locality: "",
  startLocation: "",
  radiusKm: 10,
  setting: "outside",
  date: tomorrow(),
  startTime: "17:30",
  durationHours: 4,
  timing: "flexible",
  dayPart: "Evening",
  budget: 2000,
  currency: "INR",
  transportIncluded: true,
  spendingLevel: "₹1,000–₹2,000",
  moods: ["Romantic"],
  interests: ["Foodie"],
  foodPreferences: "",
  diet: "No preference",
  allergies: "",
  avoid: "",
  accessibility: "",
  transportMode: "Cab / auto",
  environment: "Either",
  alcoholFree: true,
  privacy: "Private",
  surpriseMode: false,
  notes: "",
};
export function PlanWizardPage() {
  const navigate = useNavigate();
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });
  const coupleId = dashboard.data?.couple?.id;
  const [scope, setScope] = useState<"solo" | "shared">("solo");
  const [step, setStep] = useState(0);
  const [aiConsent, setAiConsent] = useState(false);
  const [draft, setDraft] = useState<PlanDraft>(() => {
    try {
      return {
        ...blankDraft,
        ...(JSON.parse(
          sessionStorage.getItem("pmv-plan-draft") ?? "",
        ) as Partial<PlanDraft>),
      };
    } catch {
      return blankDraft;
    }
  });
  const [validation, setValidation] = useState("");
  useEffect(
    () => sessionStorage.setItem("pmv-plan-draft", JSON.stringify(draft)),
    [draft],
  );
  const update = <K extends keyof PlanDraft>(key: K, value: PlanDraft[K]) =>
    setDraft((current) => ({ ...current, [key]: value }));
  const toggleList = (key: "moods" | "interests", value: string) =>
    update(
      key,
      draft[key].includes(value)
        ? draft[key].filter((item) => item !== value)
        : [...draft[key], value],
    );
  const generate = useMutation({
    mutationFn: () =>
      api.plans.generate(
        draft,
        scope === "shared" ? coupleId : undefined,
        aiConsent ? true : undefined,
      ),
    onSuccess: (plan) => {
      sessionStorage.removeItem("pmv-plan-draft");
      navigate(`/app/plans/${plan.id}`);
    },
    onError: (error) => {
      if (apiErrorCode(error) === "ai_consent_required") {
        setAiConsent(false);
        setValidation("Review and renew AI-processing consent to continue.");
      }
    },
  });
  const manual = useMutation({
    mutationFn: () => {
      const [hour = 17, minute = 0] = draft.startTime.split(":").map(Number);
      const endTime = `${String((hour + draft.durationHours) % 24).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
      return api.plans.create({
        title: `${draft.customOccasion || draft.occasion} in ${draft.city}`,
        summary:
          draft.notes || "A date plan ready for your own thoughtful details.",
        occasion: draft.customOccasion || draft.occasion,
        country: draft.country,
        city: draft.city,
        area: draft.locality,
        date: draft.date,
        startTime: draft.startTime,
        endTime,
        budget: draft.budget,
        currency: draft.currency,
        mood: draft.moods,
        couple: scope === "shared" ? coupleId : undefined,
        assumptions: [],
        checklist: [],
        itinerary: [],
      });
    },
    onSuccess: (plan) => navigate(`/app/plans/${plan.id}/edit`),
  });
  const next = () => {
    if (step === 2 && (!draft.date || !draft.startTime)) {
      setValidation("Choose a date and start time.");
      return;
    }
    if (step === 3 && draft.budget < 0) {
      setValidation("Budget cannot be negative.");
      return;
    }
    if (step === 4 && !draft.moods.length) {
      setValidation("Choose at least one mood.");
      return;
    }
    setValidation("");
    setStep(Math.min(5, step + 1));
  };
  return (
    <>
      <Seo
        title="Create a date plan"
        description="Build a personalised, budget-aware date itinerary."
        noIndex
      />
      <div className="mx-auto max-w-4xl">
        <div className="flex items-center justify-between">
          <button
            onClick={() => (step ? setStep(step - 1) : navigate(-1))}
            className="btn-ghost px-2"
          >
            <ArrowLeft className="size-4" />
            Back
          </button>
          <span className="text-xs font-bold text-ink/45">Saved as you go</span>
        </div>
        <div
          className="mt-3 flex gap-1.5"
          aria-label={`Planner step ${step + 1} of 6`}
        >
          {Array.from({ length: 6 }, (_, i) => (
            <span
              key={i}
              className={cn(
                "h-1.5 flex-1 rounded-full",
                i <= step ? "bg-wine" : "bg-plum/10",
              )}
            />
          ))}
        </div>
        <Card className="mt-5 p-5 sm:p-9">
          <p className="eyebrow">Step {step + 1} of 6</p>
          <h1 className="page-title">
            {
              [
                "What are we celebrating?",
                "Where will the story unfold?",
                "When do you have each other?",
                "What feels comfortable to spend?",
                "Name the feeling.",
                "The details that make it considerate.",
              ][step]
            }
          </h1>
          <p className="mt-2 muted">
            {
              [
                "No occasion needed—ordinary dates count.",
                "Start with Bhubaneswar, stay home or meet online.",
                "We’ll protect time for travel and breathing room.",
                "This is a ceiling, not a target.",
                "Choose as many as feel right.",
                "Dietary, accessibility and privacy needs are requirements—not footnotes.",
              ][step]
            }
          </p>
          <div className="mt-7">
            {step === 0 ? (
              <div className="flex flex-wrap gap-2">
                {occasions.map((item) => (
                  <ChoiceChip
                    key={item}
                    selected={draft.occasion === item}
                    onClick={() => update("occasion", item)}
                  >
                    {item}
                  </ChoiceChip>
                ))}
                {draft.occasion === "Custom occasion" ? (
                  <Field
                    className="mt-3"
                    label="Your occasion"
                    value={draft.customOccasion}
                    onChange={(e) => update("customOccasion", e.target.value)}
                  />
                ) : null}
              </div>
            ) : null}
            {step === 1 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <Select
                  label="Country"
                  value={draft.country}
                  onChange={(e) => update("country", e.target.value)}
                >
                  <option>India</option>
                  <option>Other</option>
                </Select>
                <Field
                  label="City"
                  value={draft.city}
                  onChange={(e) => update("city", e.target.value)}
                />
                <Field
                  label="Area or locality"
                  value={draft.locality}
                  onChange={(e) => update("locality", e.target.value)}
                />
                <Field
                  label="Start location (optional)"
                  value={draft.startLocation}
                  onChange={(e) => update("startLocation", e.target.value)}
                />
                <Select
                  label="Where?"
                  value={draft.setting}
                  onChange={(e) =>
                    update("setting", e.target.value as PlanDraft["setting"])
                  }
                >
                  <option value="outside">Go outside</option>
                  <option value="home">At home</option>
                  <option value="online">Online / long-distance</option>
                </Select>
                <Field
                  label="Travel radius (km)"
                  type="number"
                  min="0"
                  max="100"
                  value={draft.radiusKm}
                  onChange={(e) => update("radiusKm", Number(e.target.value))}
                />
              </div>
            ) : null}
            {step === 2 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  type="date"
                  min={tomorrow()}
                  label="Date"
                  value={draft.date}
                  onChange={(e) => update("date", e.target.value)}
                />
                <Field
                  type="time"
                  label="Start time"
                  value={draft.startTime}
                  onChange={(e) => update("startTime", e.target.value)}
                />
                <Select
                  label="Duration"
                  value={draft.durationHours}
                  onChange={(e) =>
                    update("durationHours", Number(e.target.value))
                  }
                >
                  {[2, 3, 4, 5, 6, 8].map((hour) => (
                    <option key={hour} value={hour}>
                      {hour} hours
                    </option>
                  ))}
                </Select>
                <Select
                  label="Timing"
                  value={draft.timing}
                  onChange={(e) =>
                    update("timing", e.target.value as PlanDraft["timing"])
                  }
                >
                  <option value="flexible">Flexible</option>
                  <option value="fixed">Fixed</option>
                </Select>
              </div>
            ) : null}
            {step === 3 ? (
              <div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    type="number"
                    min="0"
                    label="Total couple budget"
                    value={draft.budget}
                    onChange={(e) => update("budget", Number(e.target.value))}
                  />
                  <Select
                    label="Currency"
                    value={draft.currency}
                    onChange={(e) => update("currency", e.target.value)}
                  >
                    <option value="INR">INR ₹</option>
                    <option value="USD">USD $</option>
                  </Select>
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  {[
                    [0, "Free"],
                    [500, "Under ₹500"],
                    [1000, "₹500–₹1,000"],
                    [2000, "₹1,000–₹2,000"],
                    [5000, "₹2,000–₹5,000"],
                  ].map(([value, label]) => (
                    <ChoiceChip
                      key={String(label)}
                      selected={draft.budget === value}
                      onClick={() => update("budget", Number(value))}
                    >
                      {label}
                    </ChoiceChip>
                  ))}
                </div>
                <div className="mt-5">
                  <Toggle
                    checked={draft.transportIncluded}
                    onChange={(v) => update("transportIncluded", v)}
                    label="Include transport in this total"
                  />
                </div>
              </div>
            ) : null}
            {step === 4 ? (
              <div>
                <div className="flex flex-wrap gap-2">
                  {moods.map((item) => (
                    <ChoiceChip
                      key={item}
                      selected={draft.moods.includes(item)}
                      onClick={() => toggleList("moods", item)}
                    >
                      {item}
                    </ChoiceChip>
                  ))}
                </div>
                <p className="label mt-7">Interests</p>
                <div className="flex flex-wrap gap-2">
                  {interests.map((item) => (
                    <ChoiceChip
                      key={item}
                      selected={draft.interests.includes(item)}
                      onClick={() => toggleList("interests", item)}
                    >
                      {item}
                    </ChoiceChip>
                  ))}
                </div>
              </div>
            ) : null}
            {step === 5 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {coupleId ? (
                  <Select
                    className="sm:col-span-2"
                    label="Who can see this plan?"
                    value={scope}
                    onChange={(event) =>
                      setScope(event.target.value as "solo" | "shared")
                    }
                  >
                    <option value="solo">Only me</option>
                    <option value="shared">Both partners</option>
                  </Select>
                ) : (
                  <p className="sm:col-span-2 rounded-2xl bg-plum/5 p-3 text-sm text-ink/60">
                    This plan will be private to your account. Create a couple
                    space in Settings whenever you want to plan together.
                  </p>
                )}
                <Field
                  label="Food preferences"
                  value={draft.foodPreferences}
                  onChange={(e) => update("foodPreferences", e.target.value)}
                  placeholder="Café, Odia, Italian…"
                />
                <Select
                  label="Diet"
                  value={draft.diet}
                  onChange={(e) => update("diet", e.target.value)}
                >
                  <option>No preference</option>
                  <option>Vegetarian</option>
                  <option>Non-vegetarian</option>
                  <option>Vegan</option>
                </Select>
                <Field
                  label="Allergies"
                  value={draft.allergies}
                  onChange={(e) => update("allergies", e.target.value)}
                />
                <Field
                  label="Activities to avoid"
                  value={draft.avoid}
                  onChange={(e) => update("avoid", e.target.value)}
                />
                <Field
                  label="Accessibility requirements"
                  value={draft.accessibility}
                  onChange={(e) => update("accessibility", e.target.value)}
                />
                <Select
                  label="Transport"
                  value={draft.transportMode}
                  onChange={(e) => update("transportMode", e.target.value)}
                >
                  <option>Cab / auto</option>
                  <option>Own vehicle</option>
                  <option>Public transport</option>
                  <option>Walking</option>
                </Select>
                <div className="sm:col-span-2 grid gap-3">
                  <Toggle
                    checked={draft.alcoholFree}
                    onChange={(v) => update("alcoholFree", v)}
                    label="Alcohol-free plan"
                  />
                  <Toggle
                    checked={draft.surpriseMode}
                    onChange={(v) => update("surpriseMode", v)}
                    label="Surprise mode"
                    description="Keep revealable details separate."
                  />
                  <TextArea
                    label="Anything else?"
                    value={draft.notes}
                    onChange={(e) => update("notes", e.target.value)}
                  />
                </div>
              </div>
            ) : null}
          </div>
          {validation ? (
            <p role="alert" className="field-error mt-5">
              {validation}
            </p>
          ) : null}
          {generate.isError ? (
            <div className="mt-5">
              <ErrorState message={errorMessage(generate.error)} />
            </div>
          ) : null}
          {step === 5 ? (
            <div className="mt-6 rounded-3xl border border-wine/15 bg-blush/25 p-4">
              <label className="flex cursor-pointer items-start gap-3 text-sm leading-relaxed text-ink/70">
                <input
                  type="checkbox"
                  className="mt-1 size-4 accent-wine"
                  checked={aiConsent}
                  onChange={(event) => setAiConsent(event.target.checked)}
                />
                <span>
                  I agree that these planning inputs are sent securely by Django
                  to OpenAI solely to generate this plan. I’ll avoid unnecessary
                  sensitive notes.{" "}
                  <Link
                    to="/privacy"
                    target="_blank"
                    className="font-bold text-wine"
                  >
                    Privacy details
                  </Link>
                </span>
              </label>
            </div>
          ) : null}
          <div className="mt-8 flex justify-end">
            {step < 5 ? (
              <Button onClick={next}>
                Continue <ArrowRight className="size-4" />
              </Button>
            ) : (
              <div className="flex flex-col-reverse gap-2 sm:flex-row">
                <Button
                  variant="secondary"
                  loading={manual.isPending}
                  onClick={() => manual.mutate()}
                >
                  Create manually
                </Button>
                <Button
                  disabled={!aiConsent}
                  loading={generate.isPending}
                  onClick={() => generate.mutate()}
                >
                  <WandSparkles className="size-4" />
                  {generate.isPending
                    ? "Creating your plan…"
                    : "Create with AI"}
                </Button>
              </div>
            )}
          </div>
        </Card>
      </div>
    </>
  );
}

export function PlanDetailPage() {
  const { planId = "" } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const client = useQueryClient();
  const edit = location.pathname.endsWith("/edit");
  const query = useQuery({
    queryKey: ["plan", planId],
    queryFn: ({ signal }) => api.plans.get(planId, signal),
  });
  const consents = useQuery({
    queryKey: ["consents"],
    queryFn: api.auth.consents,
  });
  const hasAiConsent =
    consents.data?.consents.some(
      (record) => record.kind === "ai_processing" && record.granted,
    ) ?? false;
  const [editedPlan, setPlan] = useState<DatePlan | null>(null);
  const plan = editedPlan ?? query.data ?? null;
  const [addOpen, setAddOpen] = useState(false);
  const [regenerateOpen, setRegenerateOpen] = useState(false);
  const [regenerateConsent, setRegenerateConsent] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const save = useMutation({
    mutationFn: api.plans.update,
    onSuccess: (next) => {
      client.setQueryData(["plan", planId], next);
      navigate(`/app/plans/${planId}`);
    },
  });
  const duplicate = useMutation({
    mutationFn: () => api.plans.duplicate(planId),
    onSuccess: (next) => navigate(`/app/plans/${next.id}`),
  });
  const complete = useMutation({
    mutationFn: () => api.plans.complete(planId),
    onSuccess: (next) => {
      setPlan(next);
      client.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
  const regenerate = useMutation({
    mutationFn: () =>
      api.plans.regenerate(
        planId,
        hasAiConsent || regenerateConsent ? true : undefined,
      ),
    onSuccess: (next) => {
      setPlan(next);
      client.setQueryData(["plan", planId], next);
      client.invalidateQueries({ queryKey: ["consents"] });
      setRegenerateOpen(false);
      setRegenerateConsent(false);
    },
    onError: (error) => {
      if (apiErrorCode(error) === "ai_consent_required")
        client.invalidateQueries({ queryKey: ["consents"] });
    },
  });
  if (query.isLoading || !plan) return <LoadingSkeleton cards={2} />;
  if (query.isError) return <ErrorState message={errorMessage(query.error)} />;
  const setItem = (index: number, update: Partial<ItineraryItem>) =>
    setPlan({
      ...plan,
      itinerary: plan.itinerary.map((item, i) =>
        i === index ? { ...item, ...update } : item,
      ),
    });
  const reorder = (index: number, delta: number) => {
    const list = [...plan.itinerary],
      target = index + delta;
    if (target < 0 || target >= list.length) return;
    [list[index], list[target]] = [list[target]!, list[index]!];
    setPlan({
      ...plan,
      itinerary: list.map((item, i) => ({ ...item, order: i + 1 })),
    });
  };
  const calendar = async () => {
    const url = URL.createObjectURL(await api.plans.calendar(plan.id));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${plan.title}.ics`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <Seo title={plan.title} description={plan.summary} noIndex />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => navigate("/app/plans")}
          className="btn-ghost px-2"
        >
          <ArrowLeft className="size-4" />
          Plans
        </button>
        <div className="flex flex-wrap gap-2">
          {edit ? (
            <Button loading={save.isPending} onClick={() => save.mutate(plan)}>
              <Check className="size-4" />
              Save changes
            </Button>
          ) : (
            <>
              <Button variant="secondary" onClick={calendar}>
                <Download className="size-4" />
                Calendar
              </Button>
              <Link to={`/app/plans/${plan.id}/edit`} className="btn-secondary">
                <Edit3 className="size-4" />
                Edit
              </Link>
            </>
          )}
        </div>
      </div>
      <Card
        className={cn(
          "mt-4 overflow-hidden",
          edit ? "bg-white" : "bg-plum text-white",
        )}
      >
        <Badge
          tone={
            plan.status === "completed" ? "success" : edit ? "coral" : "inverse"
          }
        >
          {plan.status}
        </Badge>
        {edit ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field
              className="text-xl font-bold sm:col-span-2 lg:col-span-4"
              label="Plan title"
              value={plan.title}
              onChange={(e) => setPlan({ ...plan, title: e.target.value })}
            />
            <TextArea
              className="sm:col-span-2 lg:col-span-4"
              label="Summary"
              value={plan.summary}
              onChange={(e) => setPlan({ ...plan, summary: e.target.value })}
            />
            <Field
              label="Occasion"
              value={plan.occasion}
              onChange={(e) => setPlan({ ...plan, occasion: e.target.value })}
            />
            <Field
              label="Moods (comma separated)"
              value={plan.mood.join(", ")}
              onChange={(e) =>
                setPlan({
                  ...plan,
                  mood: e.target.value
                    .split(",")
                    .map((value) => value.trim())
                    .filter(Boolean),
                })
              }
            />
            <Field
              label="Country"
              value={plan.country}
              onChange={(e) => setPlan({ ...plan, country: e.target.value })}
            />
            <Field
              label="City"
              value={plan.city}
              onChange={(e) => setPlan({ ...plan, city: e.target.value })}
            />
            <Field
              label="Area or locality"
              value={plan.area ?? ""}
              onChange={(e) => setPlan({ ...plan, area: e.target.value })}
            />
            <Field
              type="date"
              label="Date"
              value={plan.date}
              onChange={(e) => setPlan({ ...plan, date: e.target.value })}
            />
            <Field
              type="time"
              label="Plan starts"
              value={plan.startTime}
              onChange={(e) => setPlan({ ...plan, startTime: e.target.value })}
            />
            <Field
              type="time"
              label="Plan ends"
              value={plan.endTime}
              onChange={(e) => setPlan({ ...plan, endTime: e.target.value })}
            />
            <Field
              type="number"
              min="0"
              label="Budget"
              value={plan.budget}
              onChange={(e) =>
                setPlan({ ...plan, budget: Number(e.target.value) })
              }
            />
            <Field
              maxLength={3}
              label="Currency"
              value={plan.currency}
              onChange={(e) =>
                setPlan({ ...plan, currency: e.target.value.toUpperCase() })
              }
            />
            <TextArea
              className="sm:col-span-2 lg:col-span-4"
              label="Assumptions (one per line)"
              value={plan.assumptions.join("\n")}
              onChange={(e) =>
                setPlan({
                  ...plan,
                  assumptions: e.target.value
                    .split("\n")
                    .map((value) => value.trim())
                    .filter(Boolean),
                })
              }
            />
          </div>
        ) : (
          <>
            <h1 className="mt-4 font-display text-4xl text-white">
              {plan.title}
            </h1>
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-white/70">
              {plan.summary}
            </p>
            <div className="mt-6 flex flex-wrap gap-5 text-sm">
              <span className="flex gap-2">
                <CalendarDays className="size-4 text-coral" />
                {format(parseISO(plan.date), "EEEE, d MMMM")}
              </span>
              <span className="flex gap-2">
                <Clock className="size-4 text-coral" />
                {plan.startTime}–{plan.endTime}
              </span>
              <span className="flex gap-2">
                <MapPin className="size-4 text-coral" />
                {[plan.area, plan.city].filter(Boolean).join(", ")}
              </span>
              <span className="flex gap-2">
                <IndianRupee className="size-4 text-coral" />
                {money(plan.estimatedTotal, plan.currency)}
              </span>
            </div>
          </>
        )}
      </Card>
      <div className="mt-8 grid gap-6 xl:grid-cols-[1fr_21rem]">
        <section>
          <div className="flex items-center justify-between">
            <h2 className="section-title">Your itinerary</h2>
            {edit ? (
              <Button variant="secondary" onClick={() => setAddOpen(true)}>
                <Plus className="size-4" />
                Add stop
              </Button>
            ) : null}
          </div>
          <div className="mt-5 space-y-4">
            {plan.itinerary.map((item, index) => (
              <Card
                key={item.id}
                className="relative ml-4 border-l-4 border-l-coral"
              >
                <span className="absolute -left-7 top-5 grid size-7 place-items-center rounded-full bg-wine text-xs font-bold text-white">
                  {index + 1}
                </span>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1">
                    {edit ? (
                      <>
                        <Field
                          label="Stop title"
                          value={item.title}
                          onChange={(e) =>
                            setItem(index, { title: e.target.value })
                          }
                        />
                        <div className="mt-3 grid gap-3 sm:grid-cols-2">
                          <Field
                            type="time"
                            label="Starts"
                            value={item.startTime}
                            onChange={(e) =>
                              setItem(index, { startTime: e.target.value })
                            }
                          />
                          <Field
                            type="time"
                            label="Ends"
                            value={item.endTime}
                            onChange={(e) =>
                              setItem(index, { endTime: e.target.value })
                            }
                          />
                          <Field
                            label="Category"
                            value={item.category}
                            onChange={(e) =>
                              setItem(index, { category: e.target.value })
                            }
                          />
                          <Field
                            type="number"
                            min="0"
                            label="Estimated cost"
                            value={item.estimatedCost}
                            onChange={(e) =>
                              setItem(index, {
                                estimatedCost: Number(e.target.value),
                              })
                            }
                          />
                          <Field
                            type="number"
                            min="0"
                            label="Actual cost (optional)"
                            value={item.actualCost ?? ""}
                            onChange={(e) =>
                              setItem(index, {
                                actualCost: e.target.value
                                  ? Number(e.target.value)
                                  : null,
                              })
                            }
                          />
                          <Field
                            type="number"
                            min="0"
                            label="Travel minutes"
                            value={item.travelMinutes}
                            onChange={(e) =>
                              setItem(index, {
                                travelMinutes: Number(e.target.value),
                              })
                            }
                          />
                          <Select
                            label="Booking required?"
                            value={item.bookingRequired ? "yes" : "no"}
                            onChange={(e) =>
                              setItem(index, {
                                bookingRequired: e.target.value === "yes",
                              })
                            }
                          >
                            <option value="no">No</option>
                            <option value="yes">Yes</option>
                          </Select>
                          <Field
                            label="Map search"
                            value={item.mapQuery}
                            onChange={(e) =>
                              setItem(index, { mapQuery: e.target.value })
                            }
                          />
                        </div>
                        <TextArea
                          className="mt-3"
                          label="Description"
                          value={item.description}
                          onChange={(e) =>
                            setItem(index, { description: e.target.value })
                          }
                        />
                        <Field
                          className="mt-3"
                          label="What to carry (comma separated)"
                          value={item.whatToCarry.join(", ")}
                          onChange={(e) =>
                            setItem(index, {
                              whatToCarry: e.target.value
                                .split(",")
                                .map((value) => value.trim())
                                .filter(Boolean),
                            })
                          }
                        />
                        <TextArea
                          className="mt-3"
                          label="Stop backup option"
                          value={item.backupOption}
                          onChange={(e) =>
                            setItem(index, { backupOption: e.target.value })
                          }
                        />
                      </>
                    ) : (
                      <>
                        <p className="text-xs font-bold text-wine">
                          {item.startTime}–{item.endTime} · {item.category}
                        </p>
                        <h3 className="mt-1 font-display text-2xl">
                          {item.title}
                        </h3>
                        <p className="mt-2 muted">{item.description}</p>
                        <div className="mt-4 flex flex-wrap gap-3 text-xs font-semibold text-ink/50">
                          <span>{money(item.estimatedCost)}</span>
                          {item.travelMinutes ? (
                            <span>· {item.travelMinutes} min travel</span>
                          ) : null}
                          {item.bookingRequired ? (
                            <Badge tone="warning">Booking needed</Badge>
                          ) : null}
                        </div>
                        <div className="mt-4 flex gap-2">
                          <a
                            href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(item.mapQuery)}`}
                            target="_blank"
                            rel="noreferrer"
                            className="btn-secondary"
                          >
                            <MapPin className="size-4" />
                            Directions
                          </a>
                          <Button
                            variant="ghost"
                            onClick={() =>
                              api.plans
                                .regenerateItem(plan.id, item.id)
                                .then(setPlan)
                            }
                          >
                            <RotateCcw className="size-4" />
                            Freshen this stop
                          </Button>
                        </div>
                        {item.whatToCarry.length ? (
                          <p className="mt-3 text-sm text-ink/55">
                            Bring: {item.whatToCarry.join(", ")}
                          </p>
                        ) : null}
                        {item.backupOption ? (
                          <p className="mt-2 text-sm text-ink/55">
                            Backup: {item.backupOption}
                          </p>
                        ) : null}
                      </>
                    )}
                  </div>
                  {edit ? (
                    <div className="flex flex-col">
                      <button
                        aria-label="Move up"
                        className="grid size-9 place-items-center"
                        onClick={() => reorder(index, -1)}
                      >
                        <ArrowUp className="size-4" />
                      </button>
                      <button
                        aria-label="Move down"
                        className="grid size-9 place-items-center"
                        onClick={() => reorder(index, 1)}
                      >
                        <ArrowDown className="size-4" />
                      </button>
                      <button
                        aria-label="Delete stop"
                        className="grid size-9 place-items-center text-red-600"
                        onClick={() =>
                          setPlan({
                            ...plan,
                            itinerary: plan.itinerary
                              .filter((_, i) => i !== index)
                              .map((entry, order) => ({
                                ...entry,
                                order: order + 1,
                              })),
                          })
                        }
                      >
                        <Trash2 className="size-4" />
                      </button>
                    </div>
                  ) : null}
                </div>
              </Card>
            ))}
          </div>
        </section>
        <aside className="space-y-4">
          <Card>
            <p className="eyebrow">Budget</p>
            <div className="flex items-end justify-between">
              <p className="font-display text-3xl">
                {money(plan.estimatedTotal)}
              </p>
              <Badge
                tone={
                  plan.budgetStatus === "over_budget" ? "warning" : "success"
                }
              >
                {plan.budgetStatus === "over_budget" ? "over" : "within"}{" "}
                {money(plan.budget, plan.currency)}
              </Badge>
            </div>
            <div className="mt-4 h-2 overflow-hidden rounded-full bg-plum/10">
              <div
                className="h-full rounded-full bg-sage"
                style={{
                  width: `${plan.budget ? Math.min(100, (plan.estimatedTotal / plan.budget) * 100) : 0}%`,
                }}
              />
            </div>
          </Card>
          <Card>
            <p className="eyebrow">Little thoughtful extras</p>
            {edit ? (
              <div className="mt-4 grid gap-4">
                <TextArea
                  label="Dress suggestion"
                  value={plan.dressSuggestion}
                  onChange={(e) =>
                    setPlan({ ...plan, dressSuggestion: e.target.value })
                  }
                />
                <TextArea
                  label="Gift suggestion"
                  value={plan.giftSuggestion}
                  onChange={(e) =>
                    setPlan({ ...plan, giftSuggestion: e.target.value })
                  }
                />
                <TextArea
                  label="Romantic message"
                  value={plan.romanticMessage}
                  onChange={(e) =>
                    setPlan({ ...plan, romanticMessage: e.target.value })
                  }
                />
                <TextArea
                  label="Conversation prompt"
                  value={plan.conversationPrompt}
                  onChange={(e) =>
                    setPlan({ ...plan, conversationPrompt: e.target.value })
                  }
                />
                <TextArea
                  label="Surprise clue"
                  value={plan.surpriseClue}
                  onChange={(e) =>
                    setPlan({ ...plan, surpriseClue: e.target.value })
                  }
                />
                <TextArea
                  label="Checklist (one per line)"
                  value={plan.checklist.join("\n")}
                  onChange={(e) =>
                    setPlan({
                      ...plan,
                      checklist: e.target.value
                        .split("\n")
                        .map((value) => value.trim())
                        .filter(Boolean),
                    })
                  }
                />
              </div>
            ) : (
              <>
                <Info title="Wear" text={plan.dressSuggestion} />
                <Info title="Bring" text={plan.giftSuggestion} />
                <Info title="Say" text={plan.romanticMessage} />
                <Info title="Ask each other" text={plan.conversationPrompt} />
                <Info title="Surprise clue" text={plan.surpriseClue} />
                {plan.checklist.length ? (
                  <Info title="Checklist" text={plan.checklist.join(" · ")} />
                ) : null}
              </>
            )}
          </Card>
          <Card>
            <p className="eyebrow">Plan B</p>
            {edit ? (
              <div className="mt-4 grid gap-4">
                <TextArea
                  label="Backup plan"
                  value={plan.backupPlan}
                  onChange={(e) =>
                    setPlan({ ...plan, backupPlan: e.target.value })
                  }
                />
                <TextArea
                  label="Weather-independent alternative"
                  value={plan.weatherIndependentAlternative ?? ""}
                  onChange={(e) =>
                    setPlan({
                      ...plan,
                      weatherIndependentAlternative: e.target.value,
                    })
                  }
                />
                <TextArea
                  label="Safety notes (one per line)"
                  value={plan.safetyNotes.join("\n")}
                  onChange={(e) =>
                    setPlan({
                      ...plan,
                      safetyNotes: e.target.value
                        .split("\n")
                        .map((value) => value.trim())
                        .filter(Boolean),
                    })
                  }
                />
              </div>
            ) : (
              <>
                <p className="mt-3 muted">{plan.backupPlan}</p>
                {plan.weatherIndependentAlternative ? (
                  <Info
                    title="Weather-safe option"
                    text={plan.weatherIndependentAlternative}
                  />
                ) : null}
                {plan.safetyNotes.length ? (
                  <Info
                    title="Safety notes"
                    text={plan.safetyNotes.join(" · ")}
                  />
                ) : null}
              </>
            )}
          </Card>
          {!edit ? (
            <div className="grid gap-2">
              <Link
                to={`/app/invitations/new?plan=${plan.id}`}
                className="btn-primary"
              >
                <Gift className="size-4" />
                Create invitation
              </Link>
              <Button
                variant="secondary"
                onClick={() => {
                  regenerate.reset();
                  setRegenerateOpen(true);
                }}
              >
                <RotateCcw className="size-4" />
                Regenerate whole plan
              </Button>
              <Button
                variant="secondary"
                onClick={() => duplicate.mutate()}
                loading={duplicate.isPending}
              >
                <Copy className="size-4" />
                Duplicate
              </Button>
              {plan.status !== "completed" ? (
                <Button
                  variant="secondary"
                  onClick={() => complete.mutate()}
                  loading={complete.isPending}
                >
                  <CheckCircle2 className="size-4" />
                  Mark completed
                </Button>
              ) : (
                <Link
                  to={`/app/memories?plan=${plan.id}`}
                  className="btn-secondary"
                >
                  <Heart className="size-4" />
                  Turn into a memory
                </Link>
              )}
            </div>
          ) : null}
        </aside>
      </div>
      <Modal open={addOpen} onOpenChange={setAddOpen} title="Add a stop">
        <Field
          label="Stop title"
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
        />
        <Button
          className="mt-4 w-full"
          onClick={() => {
            if (!newTitle.trim()) return;
            const item: ItineraryItem = {
              id: crypto.randomUUID(),
              order: plan.itinerary.length + 1,
              startTime: plan.endTime,
              endTime: `${String((Number(plan.endTime.split(":")[0] ?? 0) + 1) % 24).padStart(2, "0")}:${plan.endTime.split(":")[1] ?? "00"}`,
              title: newTitle,
              category: "Custom",
              description: "Add the details that matter to you.",
              estimatedCost: 0,
              travelMinutes: 0,
              bookingRequired: false,
              mapQuery: newTitle,
              whatToCarry: [],
              backupOption: "",
            };
            setPlan({ ...plan, itinerary: [...plan.itinerary, item] });
            setNewTitle("");
            setAddOpen(false);
          }}
        >
          Add to itinerary
        </Button>
      </Modal>
      <Modal
        open={regenerateOpen}
        onOpenChange={setRegenerateOpen}
        title="Regenerate the whole plan?"
        description="AI will use this plan’s date, budget, location, preferences and notes to create a fresh itinerary. Review venue details before relying on them."
      >
        {!hasAiConsent ? (
          <label className="flex items-start gap-3 rounded-2xl border border-plum/10 bg-white p-4 text-sm">
            <input
              className="mt-1 size-4 accent-wine"
              type="checkbox"
              checked={regenerateConsent}
              onChange={(event) => setRegenerateConsent(event.target.checked)}
            />
            <span>
              I consent to AI processing these planning inputs for this request.{" "}
              <Link className="font-bold text-wine" to="/privacy">
                Privacy details
              </Link>
            </span>
          </label>
        ) : (
          <StatusBanner message="Your current AI-processing consent applies. You can change it in Settings." />
        )}
        {regenerate.isError ? (
          <p role="alert" className="field-error">
            {errorMessage(regenerate.error)}
          </p>
        ) : null}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setRegenerateOpen(false)}>
            Cancel
          </Button>
          <Button
            loading={regenerate.isPending}
            disabled={!hasAiConsent && !regenerateConsent}
            onClick={() => regenerate.mutate()}
          >
            <WandSparkles className="size-4" />
            Regenerate plan
          </Button>
        </div>
      </Modal>
    </>
  );
}
function Info({ title, text }: { title: string; text: string }) {
  return (
    <div className="mt-4">
      <p className="text-xs font-bold uppercase tracking-wide text-wine">
        {title}
      </p>
      <p className="mt-1 muted">{text}</p>
    </div>
  );
}

export function MatchHubPage() {
  const navigate = useNavigate();
  const mutation = useMutation({
    mutationFn: () => api.matches.create({ demo: true }),
    onSuccess: (session) => navigate(`/app/match/${session.id}`),
  });
  return (
    <>
      <Seo
        title="Couple match"
        description="Privately find the date ideas you both want."
        noIndex
      />
      <PageHeader
        eyebrow="Private by design"
        title="Find the yes you share."
        description="Your individual choices are never shown. Only mutual likes and maybes become a match."
      />
      <div className="grid items-center gap-7 lg:grid-cols-2">
        <Card className="bg-plum text-white">
          <span className="grid size-14 place-items-center rounded-3xl bg-white/10">
            <HeartHandshake />
          </span>
          <h2 className="mt-6 font-display text-3xl text-white">
            A tiny game for two.
          </h2>
          <div className="mt-6 space-y-4">
            {[
              "Choose like, dislike, maybe or skip",
              "Your partner responds privately",
              "Only mutual matches are revealed",
              "Turn the result into a complete plan",
            ].map((item) => (
              <p key={item} className="flex gap-3 text-sm text-white/75">
                <Check className="size-5 text-coral" />
                {item}
              </p>
            ))}
          </div>
          <Button
            className="mt-7 bg-coral text-plum"
            loading={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Preparing cards…" : "Start matching"}
          </Button>
        </Card>
        <Card>
          <p className="eyebrow">Trying it alone?</p>
          <h2 className="font-display text-2xl">
            Demo mode can play the partner side.
          </h2>
          <p className="mt-3 muted">
            You’ll still see exactly how privacy and mutual reveals work before
            inviting anyone.
          </p>
          <div className="mt-6 rounded-3xl bg-blush/35 p-5">
            <p className="text-4xl">☕ 🎲 🌤️</p>
            <p className="mt-3 font-semibold text-plum">
              Food, activities, mood, budget and timing
            </p>
          </div>
        </Card>
      </div>
    </>
  );
}

export function MatchSessionPage() {
  const { sessionId = "" } = useParams();
  const navigate = useNavigate();
  const query = useQuery({
    queryKey: ["match", sessionId],
    queryFn: ({ signal }) => api.matches.get(sessionId, signal),
  });
  const respond = useMutation({
    mutationFn: ({
      optionId,
      choice,
    }: {
      optionId: string;
      choice: MatchChoice;
    }) => api.matches.respond(sessionId, optionId, choice),
    onSuccess: (next) => query.refetch().then(() => next),
  });
  if (query.isLoading) return <LoadingSkeleton cards={1} />;
  if (!query.data)
    return <ErrorState message="This matching session is unavailable." />;
  const session = query.data;
  if (session.status === "complete")
    return (
      <>
        <Seo
          title="Your mutual matches"
          description="Only the preferences you both matched on."
          noIndex
        />
        <div className="mx-auto max-w-2xl text-center">
          <span className="mx-auto grid size-16 place-items-center rounded-full bg-wine text-white">
            <Sparkles />
          </span>
          <p className="eyebrow mt-6">The reveal</p>
          <h1 className="display">
            {session.mutualMatches.length} things made you both light up.
          </h1>
          <div className="mt-8 grid gap-3 sm:grid-cols-2">
            {session.mutualMatches.map((option) => (
              <Card key={option.id} className="text-left">
                <span className="text-3xl">{option.emoji}</span>
                <p className="mt-3 text-xs font-bold text-wine">
                  {option.category}
                </p>
                <h2 className="font-display text-xl">{option.title}</h2>
              </Card>
            ))}
          </div>
          {session.mutualMatches.length ? (
            <Button className="mt-8" onClick={() => navigate("/app/plans/new")}>
              Build a plan from these <ArrowRight className="size-4" />
            </Button>
          ) : (
            <Button className="mt-8" onClick={() => navigate("/app/match")}>
              Try a fresh round
            </Button>
          )}
        </div>
      </>
    );
  const option = session.options[session.progress];
  if (!option) return <LoadingSkeleton cards={1} />;
  return (
    <>
      <Seo
        title="Match privately"
        description="Choose privately; reveal only mutual matches."
        noIndex
      />
      <div className="mx-auto max-w-lg">
        <div className="flex items-center justify-between text-xs font-bold text-ink/45">
          <span>
            Card {session.progress + 1} of {session.options.length}
          </span>
          <span>Responses stay private</span>
        </div>
        <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-plum/10">
          <div
            className="h-full bg-wine"
            style={{
              width: `${(session.progress / session.options.length) * 100}%`,
            }}
          />
        </div>
        <AnimatePresence mode="wait">
          <motion.div
            key={option.id}
            initial={{ opacity: 0, x: 20, rotate: 2 }}
            animate={{ opacity: 1, x: 0, rotate: 0 }}
            exit={{ opacity: 0, x: -20 }}
            className="mt-6 min-h-[25rem] rounded-[2.5rem] border border-plum/10 bg-white p-7 shadow-lift"
          >
            <p className="text-6xl">{option.emoji}</p>
            <p className="eyebrow mt-10">{option.category}</p>
            <h1 className="font-display text-4xl">{option.title}</h1>
            <p className="mt-3 text-lg text-ink/55">{option.description}</p>
          </motion.div>
        </AnimatePresence>
        <div className="mt-5 grid grid-cols-4 gap-2">
          {(
            [
              ["dislike", "No", X],
              ["skip", "Skip", ArrowRight],
              ["maybe", "Maybe", Star],
              ["like", "Like", Heart],
            ] satisfies Array<[MatchChoice, string, LucideIcon]>
          ).map(([choice, label, Icon]) => (
            <button
              key={String(choice)}
              aria-label={`${label} ${option.title}`}
              disabled={respond.isPending}
              onClick={() =>
                respond.mutate({
                  optionId: option.id,
                  choice: choice as MatchChoice,
                })
              }
              className={cn(
                "flex min-h-16 flex-col items-center justify-center gap-1 rounded-2xl border bg-white text-xs font-bold",
                choice === "like"
                  ? "border-wine text-wine"
                  : "border-plum/10 text-ink/60",
              )}
            >
              <Icon className="size-5" />
              {String(label)}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}

export function MatchHubV2Page() {
  const navigate = useNavigate();
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });
  const coupleId = dashboard.data?.couple?.id;
  const mutation = useMutation({
    mutationFn: () =>
      api.matches.create(
        coupleId ? { couple: coupleId, demo: false } : { demo: true },
      ),
    onSuccess: (session) => navigate(`/app/match/${session.id}`),
  });
  return (
    <>
      <Seo
        title="Couple match"
        description="Privately discover what you both want."
        noIndex
      />
      <PageHeader
        eyebrow="Private by design"
        title="Find the yes you share."
        description="Individual choices are never shown. Only mutual likes and maybes appear in the reveal."
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="bg-plum text-white">
          <HeartHandshake className="size-10 text-coral" />
          <h2 className="mt-6 font-display text-3xl text-white">
            A tiny game for {coupleId ? "two" : "one, with a demo partner"}.
          </h2>
          <div className="mt-6 space-y-3 text-sm text-white/70">
            {[
              "Respond to food, places, moods and timing",
              "Submit your complete set privately",
              "Wait for your partner—or use the simulated demo",
              "Reveal only your mutual matches",
            ].map((item) => (
              <p key={item} className="flex gap-2">
                <Check className="size-4 text-coral" />
                {item}
              </p>
            ))}
          </div>
          <Button
            className="mt-7 bg-coral text-plum"
            loading={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            Start matching
          </Button>
          {mutation.isError ? (
            <p className="mt-3 text-sm text-red-200">
              {errorMessage(mutation.error)}
            </p>
          ) : null}
        </Card>
        <Card>
          <ShieldCheck className="size-8 text-sage" />
          <h2 className="mt-5 font-display text-2xl">
            No partner surveillance. Ever.
          </h2>
          <p className="mt-3 muted">
            A partner cannot see what you disliked, skipped or marked maybe. The
            results endpoint returns only mutual positives after both people
            submit.
          </p>
        </Card>
      </div>
    </>
  );
}

export function MatchSessionV2Page() {
  const { sessionId = "" } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const client = useQueryClient();
  const [planInput, setPlanInput] = useState({
    occasion: "Casual date",
    country: user?.country || "India",
    city: user?.city || "Bhubaneswar",
    date: tomorrow(),
    startTime: "17:30",
    durationMinutes: 240,
    totalBudget: 2000,
    currency: "INR",
  });
  const [generationConsent, setGenerationConsent] = useState(false);
  const session = useQuery({
    queryKey: ["match-session", sessionId],
    queryFn: ({ signal }) => api.matches.get(sessionId, signal),
  });
  const optionsQuery = useQuery({
    queryKey: ["match-options", sessionId],
    queryFn: ({ signal }) => api.matches.options(sessionId, signal),
  });
  const revealed = session.data?.status === "revealed";
  const results = useQuery({
    queryKey: ["match-results", sessionId],
    queryFn: ({ signal }) => api.matches.results(sessionId, signal),
    enabled: revealed,
  });
  const respond = useMutation({
    mutationFn: ({
      optionId,
      choice,
    }: {
      optionId: string;
      choice: MatchChoice;
    }) => api.matches.respond(sessionId, optionId, choice),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["match-options", sessionId] });
      client.invalidateQueries({ queryKey: ["match-session", sessionId] });
    },
  });
  const submit = useMutation({
    mutationFn: () => api.matches.submit(sessionId),
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ["match-session", sessionId] }),
  });
  const generate = useMutation({
    mutationFn: () =>
      api.matches.generatePlan(
        sessionId,
        planInput,
        generationConsent ? true : undefined,
      ),
    onSuccess: (plan) => navigate(`/app/plans/${plan.id}`),
    onError: (error) => {
      if (apiErrorCode(error) === "ai_consent_required")
        setGenerationConsent(false);
    },
  });
  if (session.isLoading || optionsQuery.isLoading)
    return <LoadingSkeleton cards={1} />;
  if (session.isError || optionsQuery.isError || !session.data)
    return (
      <ErrorState message={errorMessage(session.error ?? optionsQuery.error)} />
    );
  const options = optionsQuery.data ?? [];
  const answered = options.filter((option) => option.myResponse).length;
  const current = options.find((option) => !option.myResponse);
  const emoji: Record<string, string> = {
    food: "🍽️",
    restaurant_style: "✨",
    activity: "🎨",
    mood: "💞",
    setting: "🌿",
    budget: "₹",
    day: "📅",
    time: "🌙",
  };
  if (revealed) {
    const matches = Object.entries(results.data?.matches ?? {}).flatMap(
      ([category, items]) => items.map((item) => ({ ...item, category })),
    );
    return (
      <div className="mx-auto max-w-3xl text-center">
        <Seo
          title="Your mutual matches"
          description="Only mutual preferences are revealed."
          noIndex
        />
        <span className="mx-auto grid size-16 place-items-center rounded-full bg-wine text-white">
          <Sparkles />
        </span>
        <p className="eyebrow mt-6">The reveal</p>
        <h1 className="display">
          {results.data?.mutualMatchCount ?? 0} things made you both light up.
        </h1>
        {results.isLoading ? (
          <LoadingSkeleton cards={2} />
        ) : matches.length ? (
          <div className="mt-8 grid gap-3 sm:grid-cols-2">
            {matches.map((item) => (
              <Card key={item.id} className="text-left">
                <p className="text-3xl">{emoji[item.category] ?? "♡"}</p>
                <p className="mt-3 text-xs font-bold uppercase text-wine">
                  {item.category.replaceAll("_", " ")}
                </p>
                <h2 className="font-display text-xl">{item.label}</h2>
              </Card>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No mutual matches this round"
            description="That is useful information too. Try another round or create a plan manually."
          />
        )}
        {matches.length ? (
          <Card className="mx-auto mt-8 max-w-2xl text-left">
            <h2 className="font-display text-2xl">
              Turn the matches into a real plan
            </h2>
            <p className="mt-2 muted">
              Add the practical details the matching cards intentionally kept
              private.
            </p>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field
                label="Occasion"
                value={planInput.occasion}
                onChange={(event) =>
                  setPlanInput({ ...planInput, occasion: event.target.value })
                }
              />
              <Field
                label="City"
                value={planInput.city}
                onChange={(event) =>
                  setPlanInput({ ...planInput, city: event.target.value })
                }
              />
              <Field
                type="date"
                min={tomorrow()}
                label="Date"
                value={planInput.date}
                onChange={(event) =>
                  setPlanInput({ ...planInput, date: event.target.value })
                }
              />
              <Field
                type="time"
                label="Start time"
                value={planInput.startTime}
                onChange={(event) =>
                  setPlanInput({ ...planInput, startTime: event.target.value })
                }
              />
              <Select
                label="Duration"
                value={planInput.durationMinutes}
                onChange={(event) =>
                  setPlanInput({
                    ...planInput,
                    durationMinutes: Number(event.target.value),
                  })
                }
              >
                {[120, 180, 240, 300, 360].map((minutes) => (
                  <option key={minutes} value={minutes}>
                    {minutes / 60} hours
                  </option>
                ))}
              </Select>
              <Field
                type="number"
                min="0"
                label="Total budget"
                value={planInput.totalBudget}
                onChange={(event) =>
                  setPlanInput({
                    ...planInput,
                    totalBudget: Number(event.target.value),
                  })
                }
              />
            </div>
            <label className="mt-5 flex items-start gap-3 text-sm text-ink/65">
              <input
                type="checkbox"
                className="mt-1 size-4 accent-wine"
                checked={generationConsent}
                onChange={(event) => setGenerationConsent(event.target.checked)}
              />
              <span>
                I agree that these mutual preferences and planning details are
                sent securely to OpenAI for this generation.{" "}
                <Link
                  to="/privacy"
                  target="_blank"
                  className="font-bold text-wine"
                >
                  Privacy details
                </Link>
              </span>
            </label>
          </Card>
        ) : null}
        {generate.isError ? (
          <p className="field-error mt-4" role="alert">
            {errorMessage(generate.error)}
          </p>
        ) : null}
        <Button
          className="mt-6"
          disabled={!matches.length || !generationConsent}
          loading={generate.isPending}
          onClick={() => generate.mutate()}
        >
          Generate a plan from matches
        </Button>
      </div>
    );
  }
  if (session.data.mySubmitted)
    return (
      <div className="mx-auto max-w-lg text-center">
        <Clock className="mx-auto size-12 text-wine" />
        <h1 className="page-title mt-5">Your choices are safely submitted.</h1>
        <p className="mt-3 muted">
          We’ll reveal results only when your partner has submitted too.
        </p>
        <Button
          variant="secondary"
          className="mt-6"
          onClick={() => session.refetch()}
        >
          Check again
        </Button>
      </div>
    );
  if (!current)
    return (
      <div className="mx-auto max-w-lg text-center">
        <CheckCircle2 className="mx-auto size-12 text-sage" />
        <h1 className="page-title mt-5">All cards answered.</h1>
        <p className="mt-3 muted">
          Submit once you’re happy. Your individual answers stay private.
        </p>
        <Button
          className="mt-6"
          loading={submit.isPending}
          onClick={() => submit.mutate()}
        >
          Submit my private choices
        </Button>
        {submit.isError ? (
          <p className="field-error">{errorMessage(submit.error)}</p>
        ) : null}
      </div>
    );
  return (
    <div className="mx-auto max-w-lg">
      <div className="flex justify-between text-xs font-bold text-ink/45">
        <span>
          {answered + 1} of {options.length}
        </span>
        <span>Only mutual matches reveal</span>
      </div>
      <div className="mt-3 h-1.5 rounded-full bg-plum/10">
        <div
          className="h-full rounded-full bg-wine"
          style={{
            width: `${options.length ? (answered / options.length) * 100 : 0}%`,
          }}
        />
      </div>
      <motion.div
        key={current.id}
        initial={{ opacity: 0, x: 18 }}
        animate={{ opacity: 1, x: 0 }}
        className="mt-6 min-h-96 rounded-[2.5rem] bg-white p-8 shadow-lift"
      >
        <p className="text-6xl">{emoji[current.category] ?? "♡"}</p>
        <p className="eyebrow mt-10">{current.category.replaceAll("_", " ")}</p>
        <h1 className="font-display text-4xl">{current.label}</h1>
        <p className="mt-3 muted">
          Choose what feels true for you. Nobody sees this individual response.
        </p>
      </motion.div>
      <div className="mt-5 grid grid-cols-4 gap-2">
        {(
          [
            ["dislike", "No", X],
            ["skip", "Skip", ArrowRight],
            ["maybe", "Maybe", Star],
            ["like", "Like", Heart],
          ] satisfies Array<[MatchChoice, string, LucideIcon]>
        ).map(([choice, label, Icon]) => (
          <button
            key={choice}
            aria-label={`${label} ${current.label}`}
            disabled={respond.isPending}
            onClick={() => respond.mutate({ optionId: current.id, choice })}
            className={cn(
              "flex min-h-16 flex-col items-center justify-center gap-1 rounded-2xl border bg-white text-xs font-bold",
              choice === "like"
                ? "border-wine text-wine"
                : "border-plum/10 text-ink/60",
            )}
          >
            <Icon className="size-5" />
            {label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function InvitationsPage() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["invitations"],
    queryFn: api.invitations.list,
  });
  const revoke = useMutation({
    mutationFn: api.invitations.revoke,
    onSuccess: () => client.invalidateQueries({ queryKey: ["invitations"] }),
  });
  return (
    <>
      <Seo
        title="Invitations"
        description="Private digital invitations and RSVP status."
        noIndex
      />
      <PageHeader
        eyebrow="A little anticipation"
        title="Invitations"
        description="Reveal only what feels right, when it feels right."
        action={
          <Link to="/app/invitations/new" className="btn-primary">
            <Plus className="size-4" />
            New invitation
          </Link>
        }
      />
      {query.isLoading ? (
        <LoadingSkeleton />
      ) : query.data?.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {query.data.map((invite) => (
            <Card key={invite.id}>
              <div className="flex justify-between">
                <Badge
                  tone={invite.rsvpStatus === "yes" ? "success" : "neutral"}
                >
                  RSVP {invite.rsvpStatus}
                </Badge>
                {invite.revoked ? <Badge tone="warning">Revoked</Badge> : null}
              </div>
              <h2 className="mt-5 font-display text-2xl">
                For {invite.recipientName ?? "someone special"}
              </h2>
              {invite.date ? (
                <p className="mt-1 muted">
                  {format(parseISO(invite.date), "d MMMM")} ·{" "}
                  {invite.startTime ?? invite.time ?? "Time hidden"}
                </p>
              ) : null}
              <div className="mt-5 flex gap-2">
                {invitationUrl(invite) ? (
                  <a
                    href={invitationUrl(invite)}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-secondary"
                  >
                    <ExternalLink className="size-4" />
                    Preview
                  </a>
                ) : null}
                <Button
                  variant="ghost"
                  disabled={!invitationUrl(invite)}
                  onClick={() =>
                    navigator.clipboard.writeText(invitationUrl(invite))
                  }
                >
                  <Link2 className="size-4" />
                  Copy
                </Button>
                {!invite.revoked ? (
                  <Button
                    variant="danger"
                    aria-label={`Revoke invitation for ${invite.recipientName ?? "recipient"}`}
                    onClick={() => revoke.mutate(invite.id)}
                  >
                    Revoke
                  </Button>
                ) : null}
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No invitations yet"
          description="Turn a saved plan into a private, beautiful moment of anticipation."
          action={
            <Link to="/app/invitations/new" className="btn-primary">
              Create one
            </Link>
          }
        />
      )}
    </>
  );
}

export function InvitationBuilderPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const plans = useQuery({
    queryKey: ["plans"],
    queryFn: () => api.plans.list(),
  });
  const [created, setCreated] = useState<SurpriseInvitation | null>(null);
  const [form, setForm] = useState({
    planId: new URLSearchParams(location.search).get("plan") ?? "",
    recipientName: "",
    senderName: user?.displayName ?? "",
    occasion: "A little surprise",
    date: tomorrow(),
    time: "18:30",
    dressCode: "Wear something that feels like you",
    whatToBring: "Just your curiosity",
    meetingLocation: "",
    romanticMessage:
      "I saved a little piece of the week for us. Will you come?",
    clue: "It begins before sunset",
    theme: "classic-romance" as SurpriseInvitation["theme"],
    usePin: false,
    pin: "",
    revealAt: "",
    expiresAt: "",
    showOccasion: true,
    showDateTime: true,
    showCountdown: true,
    showDressCode: true,
    showWhatToBring: true,
    showMessage: true,
    showClues: true,
    showCalendar: true,
    showLocation: false,
    showItinerary: false,
  });
  const set = (key: keyof typeof form, value: string | boolean) =>
    setForm((current) => ({ ...current, [key]: value }));
  const selectedPlan = plans.data?.find((plan) => plan.id === form.planId);
  const mutation = useMutation({
    mutationFn: () =>
      api.invitations.create({
        datePlan: form.planId,
        recipientName: form.recipientName,
        senderName: form.senderName,
        occasion: form.occasion,
        dressCode: form.dressCode,
        whatToBring: form.whatToBring,
        meetingLocation: form.meetingLocation || undefined,
        romanticMessage: form.romanticMessage,
        clues: [form.clue],
        theme: form.theme,
        visibleFields: [
          ...(form.showOccasion ? ["occasion"] : []),
          ...(form.showDateTime ? ["date", "time"] : []),
          ...(form.showCountdown ? ["countdown"] : []),
          ...(form.showDressCode ? ["dress_code"] : []),
          ...(form.showWhatToBring ? ["what_to_bring"] : []),
          ...(form.showMessage ? ["romantic_message"] : []),
          ...(form.showClues ? ["clues"] : []),
          ...(form.showCalendar ? ["calendar"] : []),
          ...(form.showLocation ? ["meeting_location"] : []),
          ...(form.showItinerary ? ["itinerary"] : []),
        ],
        pin: form.usePin ? form.pin : undefined,
        revealAt: form.revealAt
          ? new Date(form.revealAt).toISOString()
          : undefined,
        expiresAt: form.expiresAt
          ? new Date(form.expiresAt).toISOString()
          : undefined,
      }),
    onSuccess: setCreated,
  });
  if (created) {
    const shareUrl = invitationUrl(created);
    return (
      <div className="mx-auto max-w-xl text-center">
        <Seo
          title="Invitation ready"
          description="Your private invitation is ready to share."
          noIndex
        />
        <span className="mx-auto grid size-16 place-items-center rounded-full bg-emerald-100 text-emerald-700">
          <Check />
        </span>
        <h1 className="page-title mt-5">It’s ready to make their day.</h1>
        <p className="mt-3 muted">
          Only the fields you chose are visible. The link contains no email
          address.
        </p>
        <Card className="mt-7">
          <Field readOnly label="Private invitation link" value={shareUrl} />
          <Button
            className="mt-4 w-full"
            onClick={() => navigator.clipboard.writeText(shareUrl)}
          >
            <Copy className="size-4" />
            Copy secure link
          </Button>
          <a className="btn-secondary mt-2 w-full" href={shareUrl}>
            Open invitation
          </a>
        </Card>
        <Button
          variant="ghost"
          className="mt-4"
          onClick={() => navigate("/app/invitations")}
        >
          Back to invitations
        </Button>
      </div>
    );
  }
  return (
    <>
      <Seo
        title="Create an invitation"
        description="Build a private surprise invitation with precise reveal controls."
        noIndex
      />
      <PageHeader
        eyebrow="Surprise them thoughtfully"
        title="Create an invitation"
        description="You choose exactly what the recipient can see."
      />
      <div className="grid gap-6 lg:grid-cols-[1fr_.85fr]">
        <Card>
          <div className="grid gap-4 sm:grid-cols-2">
            <Select
              className="sm:col-span-2"
              label="Saved date plan"
              value={form.planId}
              onChange={(event) => set("planId", event.target.value)}
            >
              <option value="">Choose a plan</option>
              {plans.data?.map((plan) => (
                <option key={plan.id} value={plan.id}>
                  {plan.title} · {format(parseISO(plan.date), "d MMM")}
                </option>
              ))}
            </Select>
            <Field
              required
              label="Recipient name"
              value={form.recipientName}
              onChange={(e) => set("recipientName", e.target.value)}
            />
            <Field
              required
              label="From"
              value={form.senderName}
              onChange={(e) => set("senderName", e.target.value)}
            />
            <Field
              label="Occasion"
              value={form.occasion}
              onChange={(e) => set("occasion", e.target.value)}
            />
            <Field
              label="Dress code"
              value={form.dressCode}
              onChange={(e) => set("dressCode", e.target.value)}
            />
            <Field
              label="What to bring"
              value={form.whatToBring}
              onChange={(e) => set("whatToBring", e.target.value)}
            />
            <Field
              label="Meeting place (optional)"
              value={form.meetingLocation}
              onChange={(e) => set("meetingLocation", e.target.value)}
            />
            <TextArea
              className="sm:col-span-2"
              label="Romantic message"
              value={form.romanticMessage}
              onChange={(e) => set("romanticMessage", e.target.value)}
            />
            <Field
              className="sm:col-span-2"
              label="First clue"
              value={form.clue}
              onChange={(e) => set("clue", e.target.value)}
            />
            <Field
              type="datetime-local"
              label="Reveal details at (optional)"
              value={form.revealAt}
              onChange={(event) => set("revealAt", event.target.value)}
              hint="Until then, only names and RSVP status are visible."
            />
            <Field
              type="datetime-local"
              label="Expire invitation at (optional)"
              value={form.expiresAt}
              onChange={(event) => set("expiresAt", event.target.value)}
            />
          </div>
          <p className="label mt-6">Theme</p>
          <div className="flex flex-wrap gap-2">
            {[
              "classic-romance",
              "minimal",
              "sunset",
              "midnight",
              "floral",
              "adventure",
            ].map((theme) => (
              <ChoiceChip
                key={theme}
                selected={form.theme === theme}
                onClick={() => set("theme", theme)}
              >
                {theme}
              </ChoiceChip>
            ))}
          </div>
          <p className="label mt-6">Recipient can see</p>
          <div className="mt-6 grid gap-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Toggle
                checked={form.showOccasion}
                onChange={(value) => set("showOccasion", value)}
                label="Occasion"
              />
              <Toggle
                checked={form.showDateTime}
                onChange={(value) => set("showDateTime", value)}
                label="Date and time"
              />
              <Toggle
                checked={form.showCountdown}
                onChange={(value) => set("showCountdown", value)}
                label="Countdown"
              />
              <Toggle
                checked={form.showDressCode}
                onChange={(value) => set("showDressCode", value)}
                label="Dress code"
              />
              <Toggle
                checked={form.showWhatToBring}
                onChange={(value) => set("showWhatToBring", value)}
                label="What to bring"
              />
              <Toggle
                checked={form.showMessage}
                onChange={(value) => set("showMessage", value)}
                label="Romantic message"
              />
              <Toggle
                checked={form.showClues}
                onChange={(value) => set("showClues", value)}
                label="Clues"
              />
              <Toggle
                checked={form.showCalendar}
                onChange={(value) => set("showCalendar", value)}
                label="Calendar download"
              />
            </div>
            <Toggle
              checked={form.showLocation}
              onChange={(v) => set("showLocation", v)}
              label="Reveal meeting location"
            />
            <Toggle
              checked={form.showItinerary}
              onChange={(v) => set("showItinerary", v)}
              label="Reveal itinerary"
              description="Off by default to protect the surprise."
            />
            <p className="label mt-3">Link protection</p>
            <Toggle
              checked={form.usePin}
              onChange={(v) => set("usePin", v)}
              label="Require a PIN"
              description="The PIN should be shared separately."
            />
            {form.usePin ? (
              <Field
                label="Invitation PIN"
                inputMode="numeric"
                minLength={4}
                maxLength={12}
                value={form.pin}
                onChange={(event) => set("pin", event.target.value)}
                hint="4–12 characters. Share it separately from the link."
              />
            ) : null}
          </div>
          {mutation.isError ? (
            <p className="field-error mt-4">{errorMessage(mutation.error)}</p>
          ) : null}
          <Button
            className="mt-6 w-full"
            disabled={
              !form.recipientName ||
              !form.planId ||
              (form.usePin && form.pin.length < 4)
            }
            loading={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            Create secure invitation
          </Button>
        </Card>
        <InvitationPreview
          form={{
            ...form,
            date: selectedPlan?.date ?? form.date,
            time: selectedPlan?.startTime ?? form.time,
          }}
        />
      </div>
    </>
  );
}
function InvitationPreview({
  form,
}: {
  form: {
    recipientName: string;
    senderName: string;
    occasion: string;
    date: string;
    time: string;
    dressCode: string;
    romanticMessage: string;
    clue: string;
    theme: SurpriseInvitation["theme"];
  };
}) {
  return (
    <div
      className={cn(
        "sticky top-24 rounded-[2.5rem] border border-plum/10 p-7 text-center shadow-lift",
        form.theme === "classic-romance"
          ? "invite-classic"
          : `invite-${form.theme}`,
      )}
    >
      <p className="text-xs font-bold uppercase tracking-[.2em] opacity-60">
        A private invitation for
      </p>
      <h2 className="mt-3 font-display text-4xl">
        {form.recipientName || "Someone special"}
      </h2>
      <Heart className="mx-auto my-6 text-coral" fill="currentColor" />
      <p className="font-display text-2xl">{form.occasion}</p>
      <p className="mt-2 text-sm opacity-70">
        {form.date
          ? format(parseISO(form.date), "EEEE, d MMMM")
          : "Choose a date"}{" "}
        · {form.time}
      </p>
      <p className="mx-auto mt-8 max-w-sm font-display text-xl italic leading-relaxed">
        “{form.romanticMessage}”
      </p>
      <div className="mt-8 rounded-2xl border border-current/10 p-4 text-sm">
        <p className="text-xs font-bold uppercase tracking-wide opacity-55">
          Your first clue
        </p>
        <p className="mt-1">{form.clue}</p>
      </div>
      <p className="mt-6 text-xs opacity-50">
        With love, {form.senderName || "your favourite person"}
      </p>
    </div>
  );
}

export function PublicInvitationPage() {
  const { token = "" } = useParams();
  const [pin, setPin] = useState("");
  const [accessPin, setAccessPin] = useState("");
  const query = useQuery({
    queryKey: ["public-invite", token, accessPin],
    queryFn: () => api.invitations.public(token, accessPin || undefined),
    retry: false,
  });
  const mutation = useMutation({
    mutationFn: (status: SurpriseInvitation["rsvpStatus"]) =>
      api.invitations.rsvp(token, status, accessPin || undefined),
    onSuccess: () => query.refetch(),
  });
  const invitationCalendar = useMutation({
    mutationFn: () => api.invitations.calendar(token, accessPin || undefined),
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "date-invitation.ics";
      anchor.click();
      URL.revokeObjectURL(url);
    },
  });
  if (query.isLoading)
    return (
      <main className="container-app py-20">
        <LoadingSkeleton cards={1} />
      </main>
    );
  const invite = query.data;
  const accessCode = apiErrorCode(query.error);
  if (
    query.isError &&
    ["invitation_pin_required", "invitation_pin_invalid"].includes(
      accessCode ?? "",
    )
  )
    return (
      <main className="grid min-h-screen place-items-center bg-cream p-5">
        <Card className="w-full max-w-md text-center">
          <LockKeyhole className="mx-auto size-8 text-wine" />
          <h1 className="mt-4 font-display text-3xl">
            This invitation has a PIN.
          </h1>
          <p className="mt-2 muted">
            Ask the sender for the PIN and enter it here. It never appears in
            the link.
          </p>
          <Field
            className="mt-5"
            label="Invitation PIN"
            value={pin}
            onChange={(event) => setPin(event.target.value)}
            autoComplete="one-time-code"
          />
          {accessCode === "invitation_pin_invalid" ? (
            <p className="field-error">That PIN was not recognised.</p>
          ) : null}
          <Button
            className="mt-4 w-full"
            disabled={pin.length < 4}
            onClick={() => setAccessPin(pin)}
          >
            Open invitation
          </Button>
        </Card>
      </main>
    );
  if (!invite || query.isError || invite.revoked)
    return (
      <main className="grid min-h-screen place-items-center bg-cream p-5">
        <ErrorState
          message={
            invite?.revoked
              ? "This invitation has been lovingly closed by its sender."
              : "This invitation is invalid, expired or unavailable."
          }
        />
      </main>
    );
  return (
    <main
      className={cn(
        "grid min-h-screen place-items-center p-5",
        invite.theme === "classic-romance"
          ? "invite-classic"
          : `invite-${invite.theme ?? "minimal"}`,
      )}
    >
      <Seo
        title={`An invitation for ${invite.recipientName ?? "someone special"}`}
        description="A private invitation shared through PlanMyValentine."
        noIndex
      />
      <article className="w-full max-w-xl rounded-[3rem] border border-current/10 bg-white/75 p-7 text-center shadow-lift backdrop-blur sm:p-12">
        <p className="text-xs font-bold uppercase tracking-[.2em] opacity-50">
          A private invitation for
        </p>
        <h1 className="mt-3 font-display text-5xl">
          {invite.recipientName ?? "Someone special"}
        </h1>
        <Heart className="mx-auto my-6 text-coral" fill="currentColor" />
        <p className="font-display text-2xl">
          {invite.occasion ?? "A little surprise"}
        </p>
        {invite.date ? (
          <p className="mt-2 opacity-60">
            {format(parseISO(invite.date), "EEEE, d MMMM yyyy")}
            {invite.startTime || invite.time
              ? ` · ${invite.startTime ?? invite.time}`
              : ""}
          </p>
        ) : null}
        {invite.revealed === false ? (
          <div className="mt-7 rounded-2xl bg-white/50 p-5">
            <Sparkles className="mx-auto size-5 text-wine" />
            <p className="mt-2 font-semibold">
              A few details are still wrapped up.
            </p>
            {invite.revealAt ? (
              <p className="mt-1 text-xs opacity-60">
                They reveal {format(parseISO(invite.revealAt), "d MMM, h:mm a")}
              </p>
            ) : null}
          </div>
        ) : null}
        <div className="my-8 h-px bg-current/10" />
        {invite.romanticMessage ? (
          <p className="font-display text-2xl italic leading-relaxed">
            “{invite.romanticMessage}”
          </p>
        ) : null}
        {invite.dressCode || invite.whatToBring ? (
          <div className="mt-8 grid gap-3 sm:grid-cols-2">
            {invite.dressCode ? (
              <div className="rounded-2xl bg-white/50 p-4">
                <p className="text-xs font-bold uppercase opacity-50">Dress</p>
                <p className="mt-1 text-sm font-semibold">{invite.dressCode}</p>
              </div>
            ) : null}
            {invite.whatToBring ? (
              <div className="rounded-2xl bg-white/50 p-4">
                <p className="text-xs font-bold uppercase opacity-50">Bring</p>
                <p className="mt-1 text-sm font-semibold">
                  {invite.whatToBring}
                </p>
              </div>
            ) : null}
          </div>
        ) : null}
        {(invite.clues ?? []).map((clue, index) => (
          <div
            className="mt-4 rounded-2xl border border-current/10 p-4"
            key={clue}
          >
            <p className="text-xs font-bold uppercase opacity-50">
              Clue {index + 1}
            </p>
            <p className="mt-1 text-sm">{clue}</p>
          </div>
        ))}
        {invite.meetingLocation ? (
          <div className="mt-4 rounded-2xl border border-current/10 p-4">
            <p className="text-xs font-bold uppercase opacity-50">
              Meeting place
            </p>
            <p className="mt-1 text-sm font-semibold">
              {invite.meetingLocation}
            </p>
          </div>
        ) : null}
        {invite.countdownTo ? (
          <div className="mt-4 rounded-2xl bg-wine p-4 text-white">
            <p className="text-xs font-bold uppercase text-white/60">
              Countdown
            </p>
            <p className="mt-1 font-display text-2xl text-white">
              {Math.max(
                0,
                differenceInCalendarDays(
                  parseISO(invite.countdownTo),
                  new Date(),
                ),
              )}{" "}
              days to go
            </p>
          </div>
        ) : null}
        {invite.itinerary?.length ? (
          <div className="mt-6 text-left">
            <p className="text-xs font-bold uppercase tracking-wide opacity-50">
              Revealed itinerary
            </p>
            <div className="mt-3 space-y-2">
              {invite.itinerary.map((item) => (
                <div
                  key={`${item.order}-${item.title}`}
                  className="rounded-2xl bg-white/50 p-4"
                >
                  <p className="text-xs font-bold opacity-55">
                    {item.startTime ?? ""} · {item.category}
                  </p>
                  <p className="mt-1 font-display text-xl">{item.title}</p>
                  <p className="mt-1 text-sm opacity-70">{item.description}</p>
                </div>
              ))}
            </div>
          </div>
        ) : null}
        {invite.calendarUrl ? (
          <Button
            variant="secondary"
            className="mt-5 w-full"
            loading={invitationCalendar.isPending}
            onClick={() => invitationCalendar.mutate()}
          >
            <Download className="size-4" />
            Add to calendar
          </Button>
        ) : null}
        {invitationCalendar.isError ? (
          <p className="field-error mt-2" role="alert">
            {errorMessage(invitationCalendar.error)}
          </p>
        ) : null}
        <p className="mt-8 text-xs font-bold uppercase tracking-wide opacity-50">
          Can you make it?
        </p>
        <div className="mt-3 grid grid-cols-3 gap-2">
          {[
            ["yes", "I’m in"],
            ["maybe", "Maybe"],
            ["no", "Can’t make it"],
          ].map(([status, label]) => (
            <Button
              key={status}
              variant={invite.rsvpStatus === status ? "primary" : "secondary"}
              loading={mutation.isPending}
              onClick={() =>
                mutation.mutate(status as SurpriseInvitation["rsvpStatus"])
              }
            >
              {label}
            </Button>
          ))}
        </div>
        {invite.rsvpStatus && invite.rsvpStatus !== "pending" ? (
          <StatusBanner
            message={`RSVP saved: ${invite.rsvpStatus === "yes" ? "you’re in!" : invite.rsvpStatus}.`}
          />
        ) : null}
        <p className="mt-8 text-xs opacity-45">
          Sent with care by {invite.senderName ?? "someone who cares"} · No
          email addresses are exposed.
        </p>
      </article>
    </main>
  );
}

export function MilestonesPage() {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["milestones"],
    queryFn: api.milestones.list,
  });
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    occasion: "Anniversary",
    date: tomorrow(),
    recurrence: "yearly" as Milestone["recurrence"],
    reminderDays: [30, 14, 7, 3, 1] as number[],
    customReminderAt: "",
    emailEnabled: true,
    inAppEnabled: true,
    sharing: "private" as "private" | "shared",
    note: "",
  });
  const create = useMutation({
    mutationFn: () =>
      api.milestones.create({
        title: form.title,
        occasion: form.occasion,
        date: form.date,
        recurrence: form.recurrence,
        reminderDays: form.reminderDays,
        customReminderAt: form.customReminderAt
          ? new Date(form.customReminderAt).toISOString()
          : null,
        emailEnabled: form.emailEnabled,
        inAppEnabled: form.inAppEnabled,
        couple: form.sharing === "shared" ? dashboard.data?.couple?.id : null,
        active: true,
        note: form.note,
      }),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["milestones"] });
      setOpen(false);
    },
  });
  return (
    <>
      <Seo
        title="Milestones"
        description="Remember and plan for the moments that matter."
        noIndex
      />
      <PageHeader
        eyebrow="Worth remembering"
        title="Milestones"
        description="Gentle reminders for big dates and private little firsts."
        action={
          <Button onClick={() => setOpen(true)}>
            <Plus className="size-4" />
            Add milestone
          </Button>
        }
      />
      {query.isLoading ? (
        <LoadingSkeleton />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {query.data?.map((item) => {
            const days = differenceInCalendarDays(
              parseISO(item.date),
              new Date(),
            );
            return (
              <Card key={item.id}>
                <div className="flex justify-between">
                  <span className="grid size-11 place-items-center rounded-2xl bg-blush text-wine">
                    <Gift />
                  </span>
                  <Badge tone={days < 30 ? "coral" : "neutral"}>
                    {days > 0 ? `${days} days` : "Today"}
                  </Badge>
                </div>
                <h2 className="mt-5 font-display text-2xl">{item.title}</h2>
                <p className="mt-1 muted">
                  {format(parseISO(item.date), "d MMMM yyyy")} ·{" "}
                  {item.recurrence}
                </p>
                {item.reminderDays.length ? (
                  <p className="mt-3 text-xs font-semibold text-ink/55">
                    Reminders {item.reminderDays.join(", ")} days before ·{" "}
                    {[
                      item.inAppEnabled !== false ? "in-app" : "",
                      item.emailEnabled ? "email" : "",
                    ]
                      .filter(Boolean)
                      .join(" + ")}
                  </p>
                ) : null}
                {item.note ? (
                  <p className="mt-4 rounded-2xl bg-blush/25 p-3 text-sm">
                    {item.note}
                  </p>
                ) : null}
              </Card>
            );
          })}
        </div>
      )}
      <Modal open={open} onOpenChange={setOpen} title="Add a milestone">
        <div className="space-y-4">
          <Field
            label="What do you call it?"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
          <Select
            label="Occasion"
            value={form.occasion}
            onChange={(event) =>
              setForm({ ...form, occasion: event.target.value })
            }
          >
            <option>Anniversary</option>
            <option>Birthday</option>
            <option>First date</option>
            <option>Trip</option>
            <option>Personal milestone</option>
          </Select>
          <Field
            type="date"
            label="Date"
            value={form.date}
            onChange={(e) => setForm({ ...form, date: e.target.value })}
          />
          <Select
            label="Repeat"
            value={form.recurrence}
            onChange={(e) =>
              setForm({
                ...form,
                recurrence: e.target.value as Milestone["recurrence"],
              })
            }
          >
            <option value="yearly">Every year</option>
            <option value="none">Just once</option>
          </Select>
          <fieldset>
            <legend className="label">Reminder schedule</legend>
            <div className="flex flex-wrap gap-2">
              {[30, 14, 7, 3, 1].map((day) => (
                <label
                  className={cn(
                    "chip cursor-pointer",
                    form.reminderDays.includes(day) && "chip-active",
                  )}
                  key={day}
                >
                  <input
                    type="checkbox"
                    className="sr-only"
                    checked={form.reminderDays.includes(day)}
                    onChange={() =>
                      setForm((current) => ({
                        ...current,
                        reminderDays: current.reminderDays.includes(day)
                          ? current.reminderDays.filter(
                              (value) => value !== day,
                            )
                          : [...current.reminderDays, day].sort(
                              (a, b) => b - a,
                            ),
                      }))
                    }
                  />
                  {day} day{day === 1 ? "" : "s"} before
                </label>
              ))}
            </div>
          </fieldset>
          <Field
            type="datetime-local"
            label="Custom reminder (Premium)"
            value={form.customReminderAt}
            onChange={(event) =>
              setForm({ ...form, customReminderAt: event.target.value })
            }
            hint="Choose an exact reminder time. The service will explain if Premium is required."
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <Toggle
              checked={form.inAppEnabled}
              onChange={(value) => setForm({ ...form, inAppEnabled: value })}
              label="In-app reminders"
            />
            <Toggle
              checked={form.emailEnabled}
              onChange={(value) => setForm({ ...form, emailEnabled: value })}
              label="Email reminders"
              description="Email reminders require a verified address."
            />
          </div>
          {dashboard.data?.couple ? (
            <Select
              label="Who can see this milestone?"
              value={form.sharing}
              onChange={(event) =>
                setForm({
                  ...form,
                  sharing: event.target.value as "private" | "shared",
                })
              }
            >
              <option value="private">Only me</option>
              <option value="shared">Both partners in our couple space</option>
            </Select>
          ) : null}
          <TextArea
            label="Note (optional)"
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
          />
          {create.isError ? (
            <p role="alert" className="field-error">
              {errorMessage(create.error)}
            </p>
          ) : null}
          <Button
            className="w-full"
            disabled={
              !form.title.trim() ||
              !form.date ||
              (!form.emailEnabled && !form.inAppEnabled)
            }
            loading={create.isPending}
            onClick={() => create.mutate()}
          >
            Save milestone
          </Button>
        </div>
      </Modal>
    </>
  );
}

export function MemoriesPage() {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery({
    queryKey: ["memories"],
    queryFn: api.memories.list,
  });
  const [open, setOpen] = useState(
    new URLSearchParams(location.search).has("plan"),
  );
  const sourcePlanId = new URLSearchParams(location.search).get("plan") ?? "";
  const sourcePlan = useQuery({
    queryKey: ["plan", sourcePlanId],
    queryFn: () => api.plans.get(sourcePlanId),
    enabled: Boolean(sourcePlanId),
  });
  const [files, setFiles] = useState<File[]>([]);
  const [failedFiles, setFailedFiles] = useState<File[]>([]);
  const [createdMemoryId, setCreatedMemoryId] = useState("");
  const [form, setForm] = useState({
    title: "",
    date: new Date().toISOString().slice(0, 10),
    location: "Bhubaneswar",
    story: "",
    favouriteMoment: "",
    mood: ["Happy"],
    rating: 5,
    totalAmountSpent: "",
    currency: "INR",
    tags: "",
    wouldDoAgain: "yes" as "yes" | "no" | "unsure",
    photoUrls: [] as string[],
    privateNote: "",
  });
  const create = useMutation({
    mutationFn: async () => {
      const memory = await api.memories.create({
        title: form.title,
        date: form.date,
        location: form.location,
        story: form.story,
        favouriteMoment: form.favouriteMoment,
        mood: form.mood,
        rating: form.rating || null,
        totalAmountSpent: form.totalAmountSpent
          ? Number(form.totalAmountSpent)
          : null,
        currency: form.currency,
        tags: form.tags
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        wouldDoAgain:
          form.wouldDoAgain === "unsure" ? null : form.wouldDoAgain === "yes",
        privateNote: form.privateNote,
        datePlan: sourcePlanId || undefined,
        couple: sourcePlan.data?.couple || undefined,
      });
      const uploads = await Promise.allSettled(
        files.map((file) => api.memories.uploadImage(memory.id, file)),
      );
      return {
        memory,
        failed: files.filter(
          (_, index) => uploads[index]?.status === "rejected",
        ),
      };
    },
    onSuccess: ({ memory, failed }) => {
      client.invalidateQueries({ queryKey: ["memories"] });
      setCreatedMemoryId(memory.id);
      setFailedFiles(failed);
      if (!failed.length) {
        setOpen(false);
        navigate(`/app/memories/${memory.id}`);
      }
    },
  });
  const retryUploads = useMutation({
    mutationFn: () =>
      Promise.allSettled(
        failedFiles.map((file) =>
          api.memories.uploadImage(createdMemoryId, file),
        ),
      ),
    onSuccess: (results) => {
      const remaining = failedFiles.filter(
        (_, index) => results[index]?.status === "rejected",
      );
      setFailedFiles(remaining);
      client.invalidateQueries({ queryKey: ["memories"] });
      client.invalidateQueries({ queryKey: ["memory", createdMemoryId] });
      if (!remaining.length) {
        setOpen(false);
        navigate(`/app/memories/${createdMemoryId}`);
      }
    },
  });
  return (
    <>
      <Seo
        title="Memories"
        description="A private garden for the moments you have shared."
        noIndex
      />
      <PageHeader
        eyebrow="Your memory garden"
        title="Keep the feeling, not just the photo."
        description="Shared stories and separately protected private notes."
        action={
          <Button onClick={() => setOpen(true)}>
            <Plus className="size-4" />
            Add memory
          </Button>
        }
      />
      {query.isLoading ? (
        <LoadingSkeleton />
      ) : query.data?.length ? (
        <div className="columns-1 gap-4 sm:columns-2 lg:columns-3">
          {query.data.map((memory, index) => (
            <Link
              to={`/app/memories/${memory.id}`}
              key={memory.id}
              className="mb-4 block break-inside-avoid overflow-hidden rounded-3xl border border-plum/10 bg-white shadow-soft"
            >
              {memory.coverUrl ? (
                <img
                  src={memory.coverUrl}
                  alt={`Cover photo for ${memory.title}`}
                  loading="lazy"
                  className={cn(
                    "w-full object-cover",
                    index % 2 ? "h-56" : "h-44",
                  )}
                />
              ) : (
                <div
                  className={cn(
                    "grid place-items-center bg-gradient-to-br text-5xl",
                    index % 3 === 0
                      ? "h-44 from-blush to-coral/40"
                      : index % 3 === 1
                        ? "h-56 from-amber-100 to-blush"
                        : "h-48 from-emerald-100 to-blush",
                  )}
                >
                  ♡
                </div>
              )}
              <div className="p-5">
                <p className="text-xs font-bold text-wine">
                  {format(parseISO(memory.date), "d MMM yyyy")}
                </p>
                <h2 className="mt-2 font-display text-2xl">{memory.title}</h2>
                <p className="mt-2 line-clamp-3 muted">{memory.story}</p>
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          title="Your memory garden is waiting"
          description="Complete a date, add the little details, and keep what made it yours."
        />
      )}
      <Modal
        open={open}
        onOpenChange={setOpen}
        title="Add a memory"
        description="Shared fields are visible to both partners. Private notes remain yours."
      >
        <div className="space-y-4">
          <PhotoUploader onFiles={setFiles} />
          {failedFiles.length ? (
            <div
              className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
              role="alert"
            >
              <p className="font-bold">
                The memory is saved, but these photos still need uploading:
              </p>
              <p className="mt-1">
                {failedFiles.map((file) => file.name).join(", ")}
              </p>
            </div>
          ) : null}
          <Field
            label="Memory title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-3">
            <Field
              type="date"
              label="Date"
              value={form.date}
              onChange={(e) => setForm({ ...form, date: e.target.value })}
            />
            <Field
              label="Location"
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
            />
          </div>
          <TextArea
            label="The story"
            value={form.story}
            onChange={(e) => setForm({ ...form, story: e.target.value })}
          />
          <TextArea
            label="Favourite moment"
            value={form.favouriteMoment}
            onChange={(e) =>
              setForm({ ...form, favouriteMoment: e.target.value })
            }
          />
          <Field
            label="Moods (comma separated)"
            value={form.mood.join(", ")}
            onChange={(event) =>
              setForm({
                ...form,
                mood: event.target.value
                  .split(",")
                  .map((value) => value.trim())
                  .filter(Boolean),
              })
            }
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <Select
              label="Rating"
              value={String(form.rating)}
              onChange={(event) =>
                setForm({ ...form, rating: Number(event.target.value) })
              }
            >
              <option value="0">Not rated</option>
              {[5, 4, 3, 2, 1].map((rating) => (
                <option value={rating} key={rating}>
                  {rating} / 5
                </option>
              ))}
            </Select>
            <Select
              label="Would you do it again?"
              value={form.wouldDoAgain}
              onChange={(event) =>
                setForm({
                  ...form,
                  wouldDoAgain: event.target.value as "yes" | "no" | "unsure",
                })
              }
            >
              <option value="yes">Yes</option>
              <option value="no">No</option>
              <option value="unsure">Not sure</option>
            </Select>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field
              type="number"
              min="0"
              label="Amount spent"
              value={form.totalAmountSpent}
              onChange={(event) =>
                setForm({ ...form, totalAmountSpent: event.target.value })
              }
            />
            <Field
              maxLength={3}
              label="Currency"
              value={form.currency}
              onChange={(event) =>
                setForm({
                  ...form,
                  currency: event.target.value.toUpperCase(),
                })
              }
            />
          </div>
          <Field
            label="Tags (comma separated)"
            value={form.tags}
            onChange={(event) => setForm({ ...form, tags: event.target.value })}
          />
          <TextArea
            label="Private note (only you)"
            value={form.privateNote}
            onChange={(e) => setForm({ ...form, privateNote: e.target.value })}
          />
          <Button
            className="w-full"
            disabled={!form.title}
            loading={create.isPending || retryUploads.isPending}
            onClick={() =>
              createdMemoryId ? retryUploads.mutate() : create.mutate()
            }
          >
            {createdMemoryId ? "Retry failed photo uploads" : "Save memory"}
          </Button>
          {createdMemoryId ? (
            <Button
              variant="secondary"
              className="w-full"
              onClick={() => navigate(`/app/memories/${createdMemoryId}`)}
            >
              Continue without these photos
            </Button>
          ) : null}
        </div>
      </Modal>
    </>
  );
}
export function MemoryDetailPage() {
  const { memoryId = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [draft, setDraft] = useState({
    title: "",
    date: "",
    location: "",
    story: "",
    favouriteMoment: "",
    mood: "",
    privateNote: "",
    rating: 0,
    totalAmountSpent: "",
    currency: "INR",
    tags: "",
    wouldDoAgain: "unsure" as "yes" | "no" | "unsure",
  });
  const query = useQuery({
    queryKey: ["memory", memoryId],
    queryFn: () => api.memories.get(memoryId),
  });
  const update = useMutation({
    mutationFn: () =>
      api.memories.update(memoryId, {
        title: draft.title.trim(),
        date: draft.date,
        location: draft.location.trim(),
        story: draft.story.trim(),
        favouriteMoment: draft.favouriteMoment.trim(),
        mood: draft.mood
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        privateNote: draft.privateNote.trim(),
        rating: draft.rating || null,
        totalAmountSpent: draft.totalAmountSpent
          ? Number(draft.totalAmountSpent)
          : null,
        currency: draft.currency.toUpperCase(),
        tags: draft.tags
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        wouldDoAgain:
          draft.wouldDoAgain === "unsure" ? null : draft.wouldDoAgain === "yes",
      }),
    onSuccess: (memory) => {
      client.setQueryData(["memory", memoryId], memory);
      client.invalidateQueries({ queryKey: ["memories"] });
      client.invalidateQueries({ queryKey: ["dashboard"] });
      setEditOpen(false);
    },
  });
  const remove = useMutation({
    mutationFn: () => api.memories.remove(memoryId),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["memories"] }),
        client.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
      navigate("/app/memories", { replace: true });
    },
  });
  const beginEditing = (memory: Memory) => {
    setDraft({
      title: memory.title,
      date: memory.date,
      location: memory.location,
      story: memory.story,
      favouriteMoment: memory.favouriteMoment,
      mood: memory.mood.join(", "),
      privateNote: memory.privateNote ?? "",
      rating: memory.rating ?? 0,
      totalAmountSpent: String(memory.totalAmountSpent ?? ""),
      currency: memory.currency ?? "INR",
      tags: (memory.tags ?? []).join(", "),
      wouldDoAgain:
        memory.wouldDoAgain === true
          ? "yes"
          : memory.wouldDoAgain === false
            ? "no"
            : "unsure",
    });
    update.reset();
    setEditOpen(true);
  };
  if (query.isLoading) return <LoadingSkeleton cards={1} />;
  if (!query.data)
    return <ErrorState message="This memory could not be found." />;
  const memory = query.data;
  return (
    <>
      <Seo title={memory.title} description={memory.story} noIndex />
      <Link to="/app/memories" className="btn-ghost px-2">
        <ArrowLeft className="size-4" />
        Memories
      </Link>
      <div className="mt-3 flex flex-wrap justify-end gap-2">
        <Button variant="secondary" onClick={() => beginEditing(memory)}>
          <Edit3 className="size-4" />
          Edit memory
        </Button>
        <Button variant="danger" onClick={() => setDeleteOpen(true)}>
          <Trash2 className="size-4" />
          Delete memory
        </Button>
      </div>
      <div className="mx-auto mt-4 max-w-3xl">
        {memory.coverUrl ? (
          <img
            src={memory.coverUrl}
            alt={`Cover photo for ${memory.title}`}
            className="h-72 w-full rounded-[3rem] object-cover"
          />
        ) : (
          <div className="grid h-72 place-items-center rounded-[3rem] bg-gradient-to-br from-blush via-coral/30 to-wine/30 text-7xl">
            ♡
          </div>
        )}
        <div className="px-2 py-8">
          <p className="eyebrow">
            {format(parseISO(memory.date), "d MMMM yyyy")} · {memory.location}
          </p>
          <h1 className="display">{memory.title}</h1>
          <p className="mt-6 text-lg leading-relaxed text-ink/65">
            {memory.story}
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {memory.mood.map((entry) => (
              <Badge key={entry} tone="coral">
                {entry}
              </Badge>
            ))}
            {memory.rating ? (
              <Badge tone="success">{memory.rating} / 5</Badge>
            ) : null}
            {memory.totalAmountSpent != null ? (
              <Badge tone="neutral">
                {money(memory.totalAmountSpent, memory.currency ?? "INR")} spent
              </Badge>
            ) : null}
            {memory.wouldDoAgain != null ? (
              <Badge tone="neutral">
                {memory.wouldDoAgain ? "Would do again" : "One time was enough"}
              </Badge>
            ) : null}
          </div>
          {memory.tags?.length ? (
            <p className="mt-3 text-sm text-ink/55">
              Tags: {memory.tags.join(" · ")}
            </p>
          ) : null}
          <Card className="mt-7">
            <p className="eyebrow">Favourite moment</p>
            <p className="font-display text-2xl">“{memory.favouriteMoment}”</p>
          </Card>
          {memory.privateNote ? (
            <Card className="mt-4 border-dashed">
              <p className="flex items-center gap-2 text-xs font-bold text-wine">
                <ShieldCheck className="size-4" />
                Private note · only you
              </p>
              <p className="mt-3 muted">{memory.privateNote}</p>
            </Card>
          ) : null}
          {memory.photoUrls.length ? (
            <section className="mt-8">
              <h2 className="section-title">Photos</h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {memory.photoUrls.map((url, index) => (
                  <figure
                    key={url}
                    className="overflow-hidden rounded-3xl bg-white shadow-soft"
                  >
                    <img
                      src={url}
                      alt={`${memory.title}, memory photo ${index + 1}`}
                      loading="lazy"
                      className="aspect-square w-full object-cover"
                    />
                    <figcaption className="p-3">
                      <a
                        className="btn-secondary w-full"
                        href={`${url}${url.includes("?") ? "&" : "?"}download=1`}
                      >
                        <Download className="size-4" />
                        Download photo {index + 1}
                      </a>
                    </figcaption>
                  </figure>
                ))}
              </div>
            </section>
          ) : null}
        </div>
      </div>
      <Modal
        open={editOpen}
        onOpenChange={setEditOpen}
        title="Edit memory"
        description="Shared fields update for both partners. Your private note remains visible only to you."
      >
        <div className="grid gap-4">
          <Field
            label="Memory title"
            value={draft.title}
            onChange={(event) =>
              setDraft({ ...draft, title: event.target.value })
            }
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <Field
              type="date"
              label="Date"
              value={draft.date}
              onChange={(event) =>
                setDraft({ ...draft, date: event.target.value })
              }
            />
            <Field
              label="Location"
              value={draft.location}
              onChange={(event) =>
                setDraft({ ...draft, location: event.target.value })
              }
            />
          </div>
          <TextArea
            label="The story"
            value={draft.story}
            onChange={(event) =>
              setDraft({ ...draft, story: event.target.value })
            }
          />
          <TextArea
            label="Favourite moment"
            value={draft.favouriteMoment}
            onChange={(event) =>
              setDraft({ ...draft, favouriteMoment: event.target.value })
            }
          />
          <Field
            label="Moods (comma separated)"
            value={draft.mood}
            onChange={(event) =>
              setDraft({ ...draft, mood: event.target.value })
            }
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <Select
              label="Rating"
              value={String(draft.rating)}
              onChange={(event) =>
                setDraft({ ...draft, rating: Number(event.target.value) })
              }
            >
              <option value="0">Not rated</option>
              {[5, 4, 3, 2, 1].map((rating) => (
                <option value={rating} key={rating}>
                  {rating} / 5
                </option>
              ))}
            </Select>
            <Select
              label="Would you do it again?"
              value={draft.wouldDoAgain}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  wouldDoAgain: event.target.value as "yes" | "no" | "unsure",
                })
              }
            >
              <option value="yes">Yes</option>
              <option value="no">No</option>
              <option value="unsure">Not sure</option>
            </Select>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field
              type="number"
              min="0"
              label="Amount spent"
              value={draft.totalAmountSpent}
              onChange={(event) =>
                setDraft({ ...draft, totalAmountSpent: event.target.value })
              }
            />
            <Field
              maxLength={3}
              label="Currency"
              value={draft.currency}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  currency: event.target.value.toUpperCase(),
                })
              }
            />
          </div>
          <Field
            label="Tags (comma separated)"
            value={draft.tags}
            onChange={(event) =>
              setDraft({ ...draft, tags: event.target.value })
            }
          />
          <TextArea
            label="Private note (only you)"
            value={draft.privateNote}
            onChange={(event) =>
              setDraft({ ...draft, privateNote: event.target.value })
            }
          />
          {update.isError ? (
            <p role="alert" className="field-error">
              {errorMessage(update.error)}
            </p>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEditOpen(false)}>
              Cancel
            </Button>
            <Button
              loading={update.isPending}
              disabled={!draft.title.trim() || !draft.date}
              onClick={() => update.mutate()}
            >
              Save changes
            </Button>
          </div>
        </div>
      </Modal>
      <Modal
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete this memory?"
        description="Either active partner can remove shared content; the other partner’s private note and uploaded photos are preserved."
      >
        {remove.isError ? (
          <p role="alert" className="mb-4 field-error">
            {errorMessage(remove.error)}
          </p>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
            Keep memory
          </Button>
          <Button
            variant="danger"
            loading={remove.isPending}
            onClick={() => remove.mutate()}
          >
            Delete memory
          </Button>
        </div>
      </Modal>
    </>
  );
}

export function PreferencesPage() {
  const [saved, setSaved] = useState(false);
  const preferences = useQuery({
    queryKey: ["preferences"],
    queryFn: api.preferences.list,
  });
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });
  const existing = preferences.data?.[0] as
    | {
        preferredDateMoods?: string[];
        dietaryRestrictions?: string[];
        accessibilityRequirements?: string[];
        visibility?: "private" | "shared";
      }
    | undefined;
  const [selectedOverride, setSelected] = useState<string[] | null>(null);
  const [visibilityOverride, setVisibility] = useState<
    "private" | "shared" | null
  >(null);
  const [dietaryOverride, setDietary] = useState<string | null>(null);
  const [accessibilityOverride, setAccessibility] = useState<string | null>(
    null,
  );
  const selected = selectedOverride ??
    existing?.preferredDateMoods ?? ["Romantic"];
  const visibility = visibilityOverride ?? existing?.visibility ?? "private";
  const dietary =
    dietaryOverride ?? (existing?.dietaryRestrictions ?? []).join(", ");
  const accessibility =
    accessibilityOverride ??
    (existing?.accessibilityRequirements ?? []).join(", ");
  const mutation = useMutation({
    mutationFn: () =>
      api.preferences.update({
        couple:
          visibility === "shared" ? dashboard.data?.couple?.id : undefined,
        preferredDateMoods: selected,
        dietaryRestrictions: dietary
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        accessibilityRequirements: accessibility
          .split(",")
          .map((value) => value.trim())
          .filter(Boolean),
        visibility,
      }),
    onSuccess: () => {
      setSaved(true);
      preferences.refetch();
    },
  });
  return (
    <>
      <Seo
        title="Preferences"
        description="Your planning and privacy preferences."
        noIndex
      />
      <PageHeader
        eyebrow="Plans that understand you"
        title="Preferences"
        description="Shared only when you choose. Private is the default."
      />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="font-display text-2xl">Date moods & interests</h2>
          <p className="mt-2 muted">
            Used to shape suggestions, never to judge compatibility.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {moods.map((item) => (
              <ChoiceChip
                key={item}
                selected={selected.includes(item)}
                onClick={() => {
                  setSaved(false);
                  setSelected(
                    selected.includes(item)
                      ? selected.filter((x) => x !== item)
                      : [...selected, item],
                  );
                }}
              >
                {item}
              </ChoiceChip>
            ))}
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Privacy & needs</h2>
          <div className="mt-5 grid gap-3">
            <Toggle
              checked={visibility === "private"}
              onChange={(isPrivate) => {
                setSaved(false);
                setVisibility(isPrivate ? "private" : "shared");
              }}
              label="Private by default"
              description="Ask before sharing preferences with a partner."
            />
            <Field
              label="Dietary requirements"
              placeholder="Vegetarian, allergies…"
              value={dietary}
              onChange={(event) => {
                setSaved(false);
                setDietary(event.target.value);
              }}
            />
            <Field
              label="Accessibility requirements"
              placeholder="Step-free access, low-noise…"
              value={accessibility}
              onChange={(event) => {
                setSaved(false);
                setAccessibility(event.target.value);
              }}
            />
            {visibility === "shared" && !dashboard.data?.couple ? (
              <p className="field-error">
                Create a couple space before sharing preferences.
              </p>
            ) : null}
          </div>
        </Card>
      </div>
      <div className="mt-5 flex items-center justify-end gap-3">
        {saved ? (
          <span className="text-sm font-semibold text-sage">Saved</span>
        ) : null}
        <Button
          loading={mutation.isPending}
          disabled={visibility === "shared" && !dashboard.data?.couple}
          onClick={() => mutation.mutate()}
        >
          Save preferences
        </Button>
      </div>
    </>
  );
}

export function SettingsPage() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const consents = useQuery({
    queryKey: ["consents"],
    queryFn: api.auth.consents,
  });
  const aiConsent = consents.data?.consents.find(
    (record) => record.kind === "ai_processing",
  );
  const termsConsent = consents.data?.consents.find(
    (record) => record.kind === "terms_privacy",
  );
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });
  const [notifications, setNotifications] = useState(() => ({
    milestones: user?.notificationPreferences?.milestones ?? true,
    plans: user?.notificationPreferences?.plans ?? true,
    product: user?.notificationPreferences?.product ?? false,
  }));
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirmation, setDeleteConfirmation] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [message, setMessage] = useState("");
  const remove = useMutation({
    mutationFn: () =>
      api.preferences.deleteAccount(deletePassword, deleteConfirmation),
    onSuccess: () => {
      setUser(null);
      navigate("/");
    },
  });
  const saveNotifications = useMutation({
    mutationFn: () =>
      api.auth.update({ notificationPreferences: notifications }),
    onSuccess: (nextUser) => {
      setUser(nextUser);
      setMessage("Notification settings saved.");
    },
  });
  const leaveCouple = useMutation({
    mutationFn: () => api.couples.leave(dashboard.data?.couple?.id ?? ""),
    onSuccess: () => {
      if (user) setUser(user);
      navigate("/app", { replace: true });
    },
  });
  const updateAiConsent = useMutation({
    mutationFn: (granted: boolean) => api.auth.updateConsent(granted),
    onSuccess: async (data) => {
      await consents.refetch();
      setMessage(
        data.consents.find((record) => record.kind === "ai_processing")?.granted
          ? "AI planning consent enabled."
          : "AI planning consent withdrawn. Manual planning remains available.",
      );
    },
  });
  const exportData = async () => {
    const blob = await api.preferences.exportData();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "planmyvalentine-data.json";
    a.click();
    setMessage("Your export is ready.");
  };
  return (
    <>
      <Seo
        title="Settings"
        description="Notifications, security, privacy and account settings."
        noIndex
      />
      <PageHeader
        eyebrow="Your account"
        title="Settings"
        description="Control what is shared, what is sent and what stays."
      />
      <div className="grid gap-5 lg:grid-cols-[1fr_.8fr]">
        <Card>
          <h2 className="font-display text-2xl">Notifications</h2>
          <div className="mt-5 grid gap-3">
            <Toggle
              checked={notifications.milestones}
              onChange={(value) =>
                setNotifications({ ...notifications, milestones: value })
              }
              label="Milestone reminders"
              description="Email and in-app, according to your schedule."
            />
            <Toggle
              checked={notifications.plans}
              onChange={(value) =>
                setNotifications({ ...notifications, plans: value })
              }
              label="Plan reminders"
            />
            <Toggle
              checked={notifications.product}
              onChange={(value) =>
                setNotifications({ ...notifications, product: value })
              }
              label="Product updates"
              description="Off by default."
            />
          </div>
          <Button
            variant="secondary"
            className="mt-4"
            loading={saveNotifications.isPending}
            onClick={() => saveNotifications.mutate()}
          >
            Save notification settings
          </Button>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Privacy & data</h2>
          <p className="mt-2 muted">
            Export your information or permanently remove your account.
          </p>
          <div className="mt-5 grid gap-2">
            <div className="mb-2 rounded-2xl bg-blush/25 p-4 text-sm text-ink/65">
              <p className="font-bold text-plum">Your consent choices</p>
              {consents.isLoading ? (
                <p className="mt-2" role="status">
                  Loading consent status…
                </p>
              ) : consents.isError ? (
                <p className="field-error mt-2" role="alert">
                  Consent status is unavailable. Retry before changing it.
                </p>
              ) : (
                <>
                  <p className="mt-2">
                    Terms & privacy:{" "}
                    {termsConsent?.granted ? "accepted" : "not recorded"}
                    {termsConsent?.version
                      ? ` · version ${termsConsent.version}`
                      : ""}
                  </p>
                  <p className="mt-1">
                    AI processing:{" "}
                    {aiConsent?.granted ? "allowed" : "not allowed"}
                    {aiConsent?.version
                      ? ` · version ${aiConsent.version}`
                      : ""}
                  </p>
                  <Button
                    variant="secondary"
                    className="mt-3 w-full"
                    loading={updateAiConsent.isPending}
                    onClick={() => updateAiConsent.mutate(!aiConsent?.granted)}
                  >
                    {aiConsent?.granted
                      ? "Withdraw AI consent"
                      : "Allow AI planning"}
                  </Button>
                  {updateAiConsent.isError ? (
                    <p className="field-error mt-2" role="alert">
                      {errorMessage(updateAiConsent.error)}
                    </p>
                  ) : null}
                  <p className="mt-2 text-xs">
                    Withdrawing consent stops future AI requests; saved plans
                    remain available and manual planning always works.
                  </p>
                </>
              )}
            </div>
            <Button variant="secondary" onClick={exportData}>
              <Download className="size-4" />
              Export my data
            </Button>
            <Button variant="danger" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="size-4" />
              Delete account
            </Button>
          </div>
          {message ? (
            <div className="mt-4">
              <StatusBanner message={message} />
            </div>
          ) : null}
        </Card>
      </div>
      <Card className="mt-5">
        <h2 className="font-display text-2xl">Couple space</h2>
        <p className="mt-2 muted">
          Both partners have equal control. Leaving never deletes the other
          person’s account.
        </p>
        <Button
          variant="secondary"
          className="mt-4"
          disabled={!dashboard.data?.couple}
          loading={leaveCouple.isPending}
          onClick={() => leaveCouple.mutate()}
        >
          Leave couple space
        </Button>
      </Card>
      <Modal
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete your account?"
        description="This is permanent and will not delete your partner’s separate account."
      >
        <Field
          label="Current password"
          type="password"
          value={deletePassword}
          onChange={(event) => setDeletePassword(event.target.value)}
          autoComplete="current-password"
        />
        <Field
          className="mt-4"
          label="Type DELETE to confirm"
          value={deleteConfirmation}
          onChange={(event) => setDeleteConfirmation(event.target.value)}
          autoComplete="off"
        />
        {remove.isError ? (
          <p className="field-error">{errorMessage(remove.error)}</p>
        ) : null}
        <Button
          variant="danger"
          className="mt-4 w-full"
          disabled={deleteConfirmation !== "DELETE" || !deletePassword}
          loading={remove.isPending}
          onClick={() => remove.mutate()}
        >
          Permanently delete my account
        </Button>
      </Modal>
    </>
  );
}

export function SubscriptionPage() {
  const client = useQueryClient();
  const subscription = useQuery({
    queryKey: ["subscription"],
    queryFn: api.subscription.current,
  });
  const catalog = useQuery({
    queryKey: ["subscription-plans"],
    queryFn: api.subscription.plans,
  });
  const [entitlementCheckTime] = useState(Date.now);
  const storedSlug = subscription.data?.plan ?? "free";
  const billingEnd = subscription.data?.billingPeriodEnd;
  const periodActive =
    storedSlug === "founding_lifetime"
      ? !billingEnd
      : storedSlug === "free" ||
        Boolean(billingEnd && Date.parse(billingEnd) > entitlementCheckTime);
  const entitlementActive =
    storedSlug === "free" ||
    (subscription.data?.status === "active" && periodActive);
  const activeSlug = entitlementActive ? storedSlug : "free";
  const expiredPaidPlan = storedSlug !== "free" && !entitlementActive;
  const [message, setMessage] = useState("");
  const [idempotencyKeys] = useState(() => ({
    premium: crypto.randomUUID(),
    founding_lifetime: crypto.randomUUID(),
  }));
  const verify = useMutation({
    mutationFn: api.subscription.verify,
    onSuccess: () => {
      setMessage("Payment verified. Your subscription is active.");
      client.invalidateQueries({ queryKey: ["subscription"] });
    },
  });
  const checkout = useMutation({
    mutationFn: (plan: "premium" | "founding_lifetime") =>
      api.subscription.checkout(plan, idempotencyKeys[plan]),
    onSuccess: async (result) => {
      if (!result.checkout) {
        setMessage("Your subscription is active.");
        client.setQueryData(["subscription"], result.subscription);
        return;
      }
      const existing = document.querySelector<HTMLScriptElement>(
        'script[src="https://checkout.razorpay.com/v1/checkout.js"]',
      );
      if (!existing) {
        await new Promise<void>((resolve, reject) => {
          const script = document.createElement("script");
          script.src = "https://checkout.razorpay.com/v1/checkout.js";
          script.onload = () => resolve();
          script.onerror = () =>
            reject(new Error("Secure checkout could not load."));
          document.head.appendChild(script);
        });
      }
      const Razorpay = (
        window as unknown as {
          Razorpay: new (options: Record<string, unknown>) => {
            open: () => void;
          };
        }
      ).Razorpay;
      if (!Razorpay) throw new Error("Secure checkout is unavailable.");
      const details = result.checkout;
      new Razorpay({
        key: details.keyId,
        order_id: details.orderId,
        amount: details.amountSubunits,
        currency: details.currency,
        name: details.name,
        description: details.description,
        prefill: details.prefill,
        handler: (response: Record<string, string>) =>
          verify.mutate({
            razorpayOrderId: response.razorpay_order_id ?? "",
            razorpayPaymentId: response.razorpay_payment_id ?? "",
            razorpaySignature: response.razorpay_signature ?? "",
          }),
      }).open();
    },
  });
  return (
    <>
      <Seo
        title="Subscription"
        description="Manage your PlanMyValentine subscription."
        noIndex
      />
      <PageHeader
        eyebrow="Your plan"
        title="Choose how much support you want."
        description="Core privacy controls always stay available."
      />
      {subscription.isLoading || catalog.isLoading ? (
        <LoadingSkeleton cards={1} />
      ) : null}
      {catalog.isError ? (
        <ErrorState
          message="Live plan pricing is temporarily unavailable. Please retry before purchasing."
          onRetry={() => catalog.refetch()}
        />
      ) : null}
      {expiredPaidPlan ? (
        <div
          className="mb-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm font-medium text-amber-900"
          role="status"
        >
          Your {storedSlug.replaceAll("_", " ")} access expired
          {billingEnd
            ? ` on ${format(parseISO(billingEnd), "d MMMM yyyy")}`
            : ""}
          . Renew to restore paid features.
        </div>
      ) : null}
      <div className="grid gap-4 lg:grid-cols-3">
        {catalog.data
          ?.filter((plan) => plan.available)
          .map((plan) => (
            <Card
              key={plan.id}
              className={activeSlug === plan.id ? "border-wine" : ""}
            >
              <div className="flex justify-between">
                <h2 className="font-display text-2xl">{plan.name}</h2>
                {activeSlug === plan.id ? (
                  <Badge tone="success">Current</Badge>
                ) : null}
              </div>
              <p className="mt-4 font-display text-3xl">
                {money(plan.price.amountSubunits / 100, plan.price.currency)}
                {plan.billingPeriod !== "free" &&
                plan.billingPeriod !== "lifetime" ? (
                  <span className="text-base text-ink/45">
                    /{plan.billingPeriod.replace("_days", " days")}
                  </span>
                ) : null}
              </p>
              <p className="mt-3 muted">{plan.description}</p>
              <ul className="mt-4 space-y-2 text-sm text-ink/60">
                {plan.features.map((feature) => (
                  <li key={feature} className="flex gap-2">
                    <Check className="size-4 text-sage" />
                    {feature}
                  </li>
                ))}
              </ul>
              <Button
                className="mt-6 w-full"
                variant="secondary"
                disabled={
                  activeSlug === plan.id ||
                  plan.id === "free" ||
                  checkout.isPending
                }
                loading={checkout.isPending && checkout.variables === plan.id}
                onClick={() =>
                  checkout.mutate(plan.id as "premium" | "founding_lifetime")
                }
              >
                {storedSlug === plan.id && expiredPaidPlan
                  ? "Renew this plan"
                  : activeSlug === plan.id
                    ? `Current · ${subscription.data?.status ?? "active"}`
                    : plan.id === "free"
                      ? "Included"
                      : "Choose this plan"}
              </Button>
            </Card>
          ))}
      </div>
      {message ? (
        <div className="mt-5">
          <StatusBanner message={message} />
        </div>
      ) : null}
      {checkout.isError || verify.isError ? (
        <p className="field-error mt-4" role="alert">
          {errorMessage(checkout.error ?? verify.error)}
        </p>
      ) : null}
      <p className="mt-5 rounded-2xl bg-blush/30 p-4 text-sm text-ink/60">
        Payments use a mock provider in local development. Production
        architecture is prepared for Razorpay; no payment secrets enter the
        browser bundle.
      </p>
    </>
  );
}
