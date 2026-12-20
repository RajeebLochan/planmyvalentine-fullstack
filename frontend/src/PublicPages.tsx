import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import { differenceInCalendarDays, format, parseISO } from "date-fns";
import { motion } from "framer-motion";
import {
  ArrowRight,
  CalendarDays,
  Check,
  Compass,
  Gift,
  Heart,
  HeartHandshake,
  IndianRupee,
  LockKeyhole,
  MessageCircleHeart,
  PartyPopper,
  ShieldCheck,
  Sparkles,
  Stars,
  WandSparkles,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import {
  Link,
  Navigate,
  useLocation,
  useNavigate,
  useParams,
} from "react-router-dom";
import { z } from "zod";
import { api, errorMessage, isDemoMode } from "./api";
import {
  Badge,
  Button,
  Card,
  Field,
  Seo,
  Select,
  StatusBanner,
  TextArea,
  useAuth,
} from "./components";
import type { SubscriptionPlan } from "./types";

const subscriptionPrice = (plan: SubscriptionPlan) => {
  const amount = plan.price.amountSubunits / 100;
  const formatted = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: plan.price.currency,
    maximumFractionDigits: amount % 1 ? 2 : 0,
  }).format(amount);
  if (plan.billingPeriod === "free" || plan.billingPeriod === "lifetime")
    return formatted;
  return `${formatted}/${plan.billingPeriod.replace("_days", " days")}`;
};

const ideas = [
  {
    title: "Postcards to our future selves",
    meta: "₹300 · Creative · 90 min",
    text: "Choose two postcards, write what you hope the next season brings, and seal them for a future date.",
    emoji: "✉️",
  },
  {
    title: "Monsoon chai trail",
    meta: "₹700 · Foodie · 2 hr",
    text: "Taste three small favourites, score each one together and crown a shared winner.",
    emoji: "☕",
  },
  {
    title: "Golden-hour photo walk",
    meta: "Free · Outdoor · 75 min",
    text: "Take five portraits of each other and finish by choosing one for a tiny printed keepsake.",
    emoji: "🌤️",
  },
  {
    title: "The no-phone dinner",
    meta: "₹1,800 · Meaningful · 2 hr",
    text: "Put both phones away, use three thoughtful prompts and try one thing neither of you has before.",
    emoji: "🍽️",
  },
  {
    title: "At-home tasting menu",
    meta: "₹1,000 · Private · 2.5 hr",
    text: "Pick a theme, build three tiny courses and make the menu together before you cook.",
    emoji: "🕯️",
  },
  {
    title: "A bookshop choose-for-me",
    meta: "₹1,200 · Playful · 90 min",
    text: "Pick a book for each other, write why on the first page, then trade over coffee.",
    emoji: "📚",
  },
];

export function HomePage() {
  return (
    <>
      <Seo
        title="Plan beautiful moments together"
        description="Thoughtful date plans built around your budget, city, time and the two of you."
      />
      <section className="hero-glow relative overflow-hidden pb-16 pt-14 sm:pb-24 sm:pt-20">
        <div className="container-app relative grid items-center gap-12 lg:grid-cols-[1.04fr_.96fr]">
          <div>
            <Badge tone="coral">
              <Sparkles className="mr-1 size-3" />
              Made for ordinary days and big ones
            </Badge>
            <h1 className="display mt-5 max-w-3xl">
              A beautiful date starts with feeling{" "}
              <span className="italic text-wine">understood.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-ink/65 sm:text-lg">
              Turn a budget, a free evening and what you both love into a plan
              you can actually follow. Private, inclusive and thoughtful by
              default.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link to="/register" className="btn-primary">
                Plan your first date <ArrowRight className="size-4" />
              </Link>
              <Link to="/tools/random-date" className="btn-secondary">
                Try a free idea
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-xs font-semibold text-ink/55">
              <span className="flex items-center gap-2">
                <ShieldCheck className="size-4 text-sage" />
                Private by default
              </span>
              <span className="flex items-center gap-2">
                <IndianRupee className="size-4 text-sage" />
                Budget-aware
              </span>
              <span className="flex items-center gap-2">
                <HeartHandshake className="size-4 text-sage" />
                Built for every couple
              </span>
            </div>
          </div>
          <motion.div
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            className="relative mx-auto w-full max-w-lg"
          >
            <div className="romantic-orb aspect-square rounded-[3rem] p-6 sm:p-9">
              <div className="flex h-full flex-col rounded-[2.2rem] border border-white/60 bg-white/90 p-6 shadow-lift sm:p-8">
                <div className="flex items-center justify-between">
                  <span className="eyebrow">
                    <Stars className="size-3.5" />
                    Your next chapter
                  </span>
                  <span className="grid size-9 place-items-center rounded-full bg-blush text-wine">
                    <Heart className="size-4" fill="currentColor" />
                  </span>
                </div>
                <h2 className="mt-auto font-display text-3xl font-semibold">
                  Golden hour & little keepsakes
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-ink/60">
                  A slow walk, a creative surprise and dinner with nowhere else
                  to be.
                </p>
                <div className="my-5 h-px bg-plum/10" />
                <div className="grid grid-cols-3 gap-2 text-center">
                  {(
                    [
                      ["3.5 hours", CalendarDays],
                      ["₹2,100", IndianRupee],
                      ["Meaningful", Sparkles],
                    ] satisfies Array<[string, LucideIcon]>
                  ).map(([text, Icon]) => (
                    <div
                      key={String(text)}
                      className="rounded-2xl bg-cream p-3"
                    >
                      <Icon className="mx-auto size-4 text-wine" />
                      <p className="mt-1 text-xs font-bold">{String(text)}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
            <div className="absolute -bottom-5 -left-3 rounded-2xl bg-plum px-4 py-3 text-white shadow-lift">
              <p className="text-xs text-white/60">Budget check</p>
              <p className="text-sm font-bold">₹400 left for spontaneity</p>
            </div>
          </motion.div>
        </div>
      </section>
      <section className="border-y border-plum/5 bg-white/50 py-16">
        <div className="container-app">
          <div className="mx-auto max-w-2xl text-center">
            <p className="eyebrow justify-center">
              From “what should we do?” to done
            </p>
            <h2 className="section-title">
              Thoughtful enough to feel personal. Practical enough to happen.
            </h2>
          </div>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {(
              [
                [
                  "Tell us what feels right",
                  "Budget, time, mood, dietary needs and accessibility—without making it feel like admin.",
                  Compass,
                ],
                [
                  "Make it yours",
                  "Edit every detail, or privately match preferences with your partner.",
                  WandSparkles,
                ],
                [
                  "Keep the good part",
                  "Send an invitation and turn completed dates into shared memories.",
                  HeartHandshake,
                ],
              ] satisfies Array<[string, string, LucideIcon]>
            ).map(([title, text, Icon], index) => (
              <Card key={String(title)}>
                <span className="grid size-12 place-items-center rounded-2xl bg-blush/60 text-wine">
                  <Icon className="size-6" />
                </span>
                <p className="mt-5 text-xs font-bold text-coral">
                  0{index + 1}
                </p>
                <h3 className="mt-1 font-display text-xl font-semibold">
                  {String(title)}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-ink/60">
                  {String(text)}
                </p>
              </Card>
            ))}
          </div>
        </div>
      </section>
      <section className="container-app py-16 sm:py-24">
        <div className="rounded-[2.5rem] bg-plum px-6 py-12 text-center text-white shadow-lift">
          <h2 className="mx-auto max-w-2xl font-display text-3xl font-semibold text-white sm:text-4xl">
            Less pressure to create the perfect date. More space to be present
            for it.
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-sm text-white/65">
            Start alone, invite a partner later, or privately match and reveal
            only mutual choices.
          </p>
          <Link
            to="/register"
            className="btn mt-7 bg-coral text-plum hover:bg-white"
          >
            Create your free space
          </Link>
        </div>
      </section>
    </>
  );
}

type MarketingKind =
  | "features"
  | "how"
  | "pricing"
  | "ideas"
  | "about"
  | "privacy"
  | "terms"
  | "deletion"
  | "contact";
export function MarketingPage({ kind }: { kind: MarketingKind }) {
  const { city } = useParams();
  const [sent, setSent] = useState(false);
  const planCatalog = useQuery({
    queryKey: ["subscription-plans"],
    queryFn: api.subscription.plans,
    enabled: kind === "pricing",
  });
  const contact = useMutation({
    mutationFn: (data: {
      name: string;
      email: string;
      subject?: string;
      message: string;
      website?: string;
    }) => api.public.contact(data),
    onSuccess: () => setSent(true),
  });
  if (kind === "features") {
    const features: Array<[string, string, LucideIcon]> = [
      [
        "Actionable date plans",
        "A timed itinerary, cost breakdown, packing list, prompt and weather-safe backup.",
        CalendarDays,
      ],
      [
        "Private couple matching",
        "Individual responses stay private; only mutual matches appear.",
        HeartHandshake,
      ],
      [
        "Surprise invitations",
        "Share exactly what you choose, with optional PIN and timed reveals.",
        Gift,
      ],
      [
        "Milestones",
        "Remember anniversaries, firsts and private little dates.",
        PartyPopper,
      ],
      [
        "Memory garden",
        "Keep stories and photos, with separately protected private notes.",
        Heart,
      ],
      [
        "Safety and dignity",
        "No live tracking, partner surveillance or secrets in URLs.",
        LockKeyhole,
      ],
    ];
    return (
      <>
        <Seo
          title="Features"
          description="Plan dates, match privately, send invitations and keep memories."
        />
        <MarketingHero
          eyebrow="Everything around the date"
          title="From first idea to favourite memory."
          text="A shared space for discovery, planning and remembering—made to support closeness, never monitor it."
        />
        <div className="container-app grid gap-4 pb-20 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(([title, text, Icon]) => (
            <Card key={String(title)}>
              <span className="grid size-12 place-items-center rounded-2xl bg-blush text-wine">
                <Icon />
              </span>
              <h2 className="mt-5 font-display text-xl">{String(title)}</h2>
              <p className="mt-2 muted">{String(text)}</p>
            </Card>
          ))}
        </div>
      </>
    );
  }
  if (kind === "how")
    return (
      <>
        <Seo
          title="How it works"
          description="Six simple steps turn your preferences into an editable date plan."
        />
        <MarketingHero
          eyebrow="Six small steps"
          title="A plan that fits your real life."
          text="You stay in control. Every generated detail can be edited, reordered or replaced."
        />
        <div className="container-app mx-auto max-w-3xl pb-20">
          {[
            "Choose the occasion",
            "Pick a place or stay in",
            "Set the time",
            "Protect your budget",
            "Name the mood",
            "Add the needs that matter",
          ].map((title, index) => (
            <div key={title} className="grid grid-cols-[3rem_1fr] gap-4 pb-7">
              <span className="grid size-11 place-items-center rounded-full bg-wine font-bold text-white">
                {index + 1}
              </span>
              <div>
                <h2 className="font-display text-xl">{title}</h2>
                <p className="mt-1 muted">
                  {
                    [
                      "Anniversary, first date or an ordinary Tuesday.",
                      "Choose any city, outside, online or at home.",
                      "Flexible or fixed, with realistic travel time.",
                      "Estimated costs are recalculated—not blindly trusted.",
                      "Romantic, playful, quiet, adventurous, or your own mix.",
                      "Diet, allergies, accessibility, transport and privacy.",
                    ][index]
                  }
                </p>
              </div>
            </div>
          ))}
        </div>
      </>
    );
  if (kind === "pricing") {
    return (
      <>
        <Seo
          title="Pricing"
          description="Start free, with optional Premium and Founding Lifetime plans."
        />
        <MarketingHero
          eyebrow="Simple, transparent plans"
          title="The important things stay free."
          text="Privacy controls, data export and account deletion are never paywalled."
        />
        <div className="container-app grid gap-5 pb-20 lg:grid-cols-3">
          {planCatalog.isLoading ? (
            <p
              className="lg:col-span-3 rounded-2xl bg-white p-5 text-center text-sm text-ink/60"
              role="status"
            >
              Loading current prices…
            </p>
          ) : null}
          {planCatalog.isError ? (
            <div className="lg:col-span-3">
              <p
                className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"
                role="alert"
              >
                Live pricing is temporarily unavailable. Refresh before choosing
                a plan.
              </p>
            </div>
          ) : null}
          {planCatalog.data
            ?.filter((plan) => plan.available)
            .map((plan, index) => (
              <Card
                key={plan.id}
                className={
                  index === 1 ? "bg-plum text-white lg:-translate-y-4" : ""
                }
              >
                <h2
                  className={
                    index === 1
                      ? "font-display text-2xl text-white"
                      : "font-display text-2xl"
                  }
                >
                  {plan.name}
                </h2>
                <p
                  className={
                    index === 1
                      ? "mt-4 font-display text-4xl text-white"
                      : "mt-4 font-display text-4xl text-plum"
                  }
                >
                  {subscriptionPrice(plan)}
                </p>
                <ul className="my-7 space-y-3">
                  {plan.features.map((item) => (
                    <li key={item} className="flex gap-2 text-sm">
                      <Check className="size-4 text-coral" />
                      {item}
                    </li>
                  ))}
                </ul>
                <Link
                  to="/register"
                  className={
                    index === 1
                      ? "btn w-full bg-coral text-plum"
                      : "btn-secondary w-full"
                  }
                >
                  Choose {plan.name}
                </Link>
              </Card>
            ))}
        </div>
      </>
    );
  }
  if (kind === "ideas") {
    const place = city ? city[0]?.toUpperCase() + city.slice(1) : "anywhere";
    return (
      <>
        <Seo
          title={`Date ideas in ${place}`}
          description={`Budget-aware date ideas for couples in ${place}.`}
        />
        <MarketingHero
          eyebrow="A little inspiration"
          title={`Date ideas for ${place}.`}
          text="Realistic ideas you can adapt. Generic suggestions never pretend an unverified venue is a real recommendation."
        />
        <div className="container-app grid gap-4 pb-20 sm:grid-cols-2 lg:grid-cols-3">
          {ideas.map((idea) => (
            <IdeaCard key={idea.title} idea={idea} />
          ))}
        </div>
      </>
    );
  }
  if (kind === "contact")
    return (
      <>
        <Seo title="Contact" description="Get in touch with PlanMyValentine." />
        <div className="container-app max-w-xl py-16">
          <h1 className="page-title">Tell us what’s on your mind.</h1>
          <p className="mt-3 muted">
            Privacy requests, feedback or support. We aim to reply within two
            working days.
          </p>
          <Card className="mt-8">
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                const data = new FormData(event.currentTarget);
                contact.mutate({
                  name: String(data.get("name") ?? ""),
                  email: String(data.get("email") ?? ""),
                  subject: String(data.get("subject") ?? "") || undefined,
                  message: String(data.get("message") ?? ""),
                  website: String(data.get("website") ?? "") || undefined,
                });
              }}
            >
              <Field required name="name" label="Name" />
              <Field required name="email" type="email" label="Email" />
              <Field name="subject" label="Subject (optional)" />
              <TextArea required name="message" label="Message" />
              <input
                className="hidden"
                name="website"
                tabIndex={-1}
                autoComplete="off"
                aria-hidden="true"
              />
              {contact.isError ? (
                <p className="field-error" role="alert">
                  {errorMessage(contact.error)}
                </p>
              ) : null}
              <Button className="w-full" loading={contact.isPending}>
                Send message
              </Button>
              {sent ? (
                <StatusBanner message="Thank you—your note is ready for our support queue." />
              ) : null}
            </form>
          </Card>
        </div>
      </>
    );
  const content = {
    about: [
      "About PlanMyValentine",
      "Love deserves care, not performance.",
      "The best dates are not always expensive or spectacular. They feel considered. We’re building a private, inclusive place that turns intention into time together—year round.",
    ],
    privacy: [
      "Privacy policy",
      "Your relationship information stays private by default.",
      "We never support live location tracking, partner surveillance or exposing private match responses. Export, leave a couple space or delete your account at any time.",
    ],
    terms: [
      "Terms and conditions",
      "Helpful planning, with clear limits.",
      "Suggestions are not professional advice. Confirm venue, weather, price, accessibility and availability before your date. You retain ownership of content you add.",
    ],
    deletion: [
      "Data deletion",
      "Your data, your choice.",
      "Request export or deletion in Settings → Privacy & data. We verify requests; deleting a couple does not silently delete another person’s private account.",
    ],
  } as const;
  const legalSections = {
    privacy: [
      {
        heading: "Who controls your information",
        body: "PlanMyValentine is the controller for information handled by this service. Privacy questions, access requests and complaints can be sent to privacy@planmyvalentine.app. The launch operator’s legal identity and service address must also appear in the production imprint before public release.",
      },
      {
        heading: "Information we collect",
        body: "We process account and verification details; profile, city and time-zone settings; couple membership and invitations; planning preferences; plans, matches, milestones, RSVPs, memories and photos; consent and notification choices; subscription and payment references; security, usage and audit metadata; and messages you send to support. We do not provide live location tracking or partner surveillance.",
      },
      {
        heading: "Why we use it",
        body: "We use this information to create and secure accounts, provide private shared features, generate requested plans, deliver reminders, process purchases, answer support requests, prevent abuse, keep required records and improve reliability. Depending on the activity, the basis is performance of the service contract, your consent, compliance with law, or our legitimate interest in operating a safe and dependable service.",
      },
      {
        heading: "AI date planning",
        body: "Only after affirmative consent, relevant planning inputs—such as location, budget, dietary needs, allergies, accessibility needs, interests and notes—are sent from Django to OpenAI to generate the requested plan. We configure Responses API requests with store=false and do not send account passwords, payment secrets or partner-private match responses. OpenAI may retain API data for abuse monitoring under its current policies, generally for up to 30 days. You can withdraw AI consent and continue with manual planning.",
      },
      {
        heading: "Processors and disclosures",
        body: "We use carefully selected providers for hosting, private object storage, email, OpenAI generation and Razorpay payments. They receive only what is needed for their role and act under their own terms and applicable data-processing commitments. We may disclose information when legally required, to protect users or the service, or during a properly controlled business transfer. We do not sell relationship data.",
      },
      {
        heading: "Cookies, local storage and transfers",
        body: "Strictly necessary cookies protect authentication and CSRF sessions. Session or local storage keeps in-progress forms and, only when explicitly enabled for tests, isolated demo data. We do not require advertising trackers for the MVP. Providers may process data outside your state or country; use the service only after the operator has documented appropriate contractual and legal transfer safeguards.",
      },
      {
        heading: "Retention and security",
        body: "Account content is kept while your account is active and then deleted or anonymised when no longer needed, subject to verified deletion requests, fraud prevention, payment, tax, dispute and legal obligations. Expired tokens and invitations are removed on operational schedules; backups age out on the documented backup cycle. We use access controls, private-by-default permissions, encryption in transit, hashed secrets, audit events and restricted media access, but no online service can promise absolute security.",
      },
      {
        heading: "Your choices and rights",
        body: "You can access and correct profile data, export your account, withdraw AI and marketing choices, leave a couple, revoke invitations, delete memories and request account deletion from Settings. Depending on applicable law, you may also request restriction, objection, portability or correction and complain to a competent data-protection authority. Withdrawing consent does not invalidate earlier lawful processing.",
      },
      {
        heading: "Children and policy changes",
        body: "The service is intended for adults able to enter a contract and is not directed to children. We will date material policy updates and request renewed consent when a change requires it. Contact privacy@planmyvalentine.app if you believe a child’s information was provided.",
      },
    ],
    terms: [
      {
        heading: "Eligibility and accounts",
        body: "You must be legally able to accept these terms and provide accurate account details. Keep credentials and invitation links private, notify us of suspected compromise, and use only accounts and couple spaces you are authorised to access. You are responsible for activity performed through your account unless the law provides otherwise.",
      },
      {
        heading: "The service",
        body: "PlanMyValentine provides planning, matching, invitation, reminder and memory tools. Features may evolve, but privacy controls, export and account deletion are not conditioned on a paid plan. Service availability is not guaranteed without interruption, and scheduled maintenance or safety work may temporarily limit access.",
      },
      {
        heading: "Couple spaces and acceptable use",
        body: "Both active partners control shared content, while private match responses and private memory notes remain personal. Do not use the service for harassment, surveillance, coercion, impersonation, unlawful or explicit content, malware, scraping, credential sharing, or attempts to bypass access, usage or payment controls. Do not upload content you lack permission to use.",
      },
      {
        heading: "Your content",
        body: "You retain ownership of content you submit. You grant PlanMyValentine a limited licence to host, process, back up and display it only as needed to provide and secure the service. Shared content may remain available to the other active partner according to the deletion and departure rules; one person’s account deletion does not silently delete the other person’s account or private data.",
      },
      {
        heading: "AI, venues and safety",
        body: "Generated plans are suggestions, not professional, medical, legal, financial or relationship counselling. Verify venues, prices, hours, bookings, weather, travel, dietary safety, accessibility and local conditions yourself. Demo venues are labelled unverified. Use reasonable judgement, follow local law and contact qualified professionals or emergency services when appropriate.",
      },
      {
        heading: "Subscriptions and payments",
        body: "Current prices, currency, billing period, included features and fair-use limits are shown before checkout and come from the server’s plan catalogue. Razorpay processes payment details; PlanMyValentine stores provider references rather than card credentials. Statutory cancellation and refund rights apply. Any additional refund policy, taxes and renewal terms must be presented at checkout before live sales are enabled.",
      },
      {
        heading: "Suspension and termination",
        body: "You may stop using the service and delete your account at any time. We may restrict or suspend access when reasonably necessary for security, abuse, non-payment, legal compliance or material breach, with notice where practicable. Provisions that by their nature should survive—such as payment records, ownership, disclaimers and liability limits—continue after termination.",
      },
      {
        heading: "Intellectual property and third parties",
        body: "The PlanMyValentine name, interface and service code are protected by applicable intellectual-property law. Third-party maps, venues, OpenAI, Razorpay and linked sites are governed by their own terms. A link or generated mention is not an endorsement or guarantee.",
      },
      {
        heading: "Warranties and liability",
        body: "The service is provided with reasonable care but, to the extent permitted by law, without warranties that every suggestion, venue or result will be accurate or suitable. Nothing excludes liability that cannot lawfully be excluded. Otherwise, liability is limited to reasonably foreseeable direct loss and excludes indirect or consequential loss to the extent permitted by law.",
      },
      {
        heading: "Law, changes and contact",
        body: "These terms are governed by applicable laws of India, without overriding mandatory consumer rights. Courts or forums with lawful jurisdiction may hear disputes after good-faith support escalation. Material changes will be dated and, where required, presented for renewed acceptance. Contact legal@planmyvalentine.app with terms questions.",
      },
    ],
    deletion: [
      {
        heading: "Delete from Settings",
        body: "An authenticated user can export data first, then choose Delete account and confirm with the current password and the word DELETE. If you cannot sign in, contact privacy@planmyvalentine.app from the account email so we can verify the request without exposing data to an impostor.",
      },
      {
        heading: "What is removed",
        body: "Deletion removes or anonymises the account, profile, solo plans, preferences, tokens, notifications and other user-owned content that is not required for another person’s rights or a legal obligation. Private media is removed from active storage through the application’s deletion workflow; audit entries are minimised or anonymised where retention remains necessary.",
      },
      {
        heading: "Shared and partner-owned information",
        body: "Deleting or leaving never deletes the other partner’s account, private notes or partner-owned images. Shared plans, milestones and memories are transferred, detached or tombstoned according to the surviving partner’s access and ownership. Active invitations created by a departing user are revoked or safely transferred so old links do not continue exposing shared plans.",
      },
      {
        heading: "Records we may retain",
        body: "Payment, refund, chargeback, fraud-prevention, security and tax records may be retained for the period required by law or to resolve disputes. They are access-restricted and not used to recreate deleted relationship content. De-identified aggregate metrics may remain when they can no longer identify you.",
      },
      {
        heading: "Timing and backups",
        body: "Verified requests are processed without undue delay, with a target of 30 days unless identity verification, legal duties or a complex shared-data issue requires more time. Deleted data may remain temporarily in encrypted, access-restricted backups until the documented backup rotation expires and is not restored except for disaster recovery.",
      },
      {
        heading: "Questions or complaints",
        body: "We will confirm the outcome or explain any lawful exception. Contact privacy@planmyvalentine.app if something remains visible, if you want a specific memory or photo removed, or if you wish to exercise another applicable privacy right.",
      },
    ],
  } as const;
  const [title, heading, text] = content[kind];
  const sections = kind === "about" ? [] : legalSections[kind];
  return (
    <>
      <Seo title={title} description={text} />
      <article className="container-app max-w-3xl py-20">
        <p className="eyebrow">Plain language</p>
        <h1 className="display">{heading}</h1>
        <p className="mt-7 text-lg leading-relaxed text-ink/65">{text}</p>
        <div className="mt-8 space-y-4">
          {sections.map((section) => (
            <Card key={section.heading}>
              <h2 className="font-display text-2xl">{section.heading}</h2>
              <p className="mt-3 text-sm leading-relaxed text-ink/65">
                {section.body}
              </p>
            </Card>
          ))}
        </div>
        {kind !== "about" ? (
          <p className="mt-5 text-sm text-ink/50">
            Effective 1 August 2026 · Policy version 2026-08-01 · Contact
            privacy@planmyvalentine.app for help.
          </p>
        ) : null}
      </article>
    </>
  );
}

function MarketingHero({
  eyebrow,
  title,
  text,
}: {
  eyebrow: string;
  title: string;
  text: string;
}) {
  return (
    <section className="container-app py-14 sm:py-20">
      <div className="max-w-3xl">
        <p className="eyebrow">{eyebrow}</p>
        <h1 className="display">{title}</h1>
        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-ink/60">
          {text}
        </p>
      </div>
    </section>
  );
}
function IdeaCard({ idea }: { idea: (typeof ideas)[number] }) {
  return (
    <Card>
      <span className="text-3xl">{idea.emoji}</span>
      <p className="mt-4 text-xs font-bold uppercase tracking-wider text-wine">
        {idea.meta}
      </p>
      <h2 className="mt-2 font-display text-xl">{idea.title}</h2>
      <p className="mt-2 muted">{idea.text}</p>
    </Card>
  );
}

type ToolKind = "anniversary" | "days" | "random" | "budget" | "message";
export function ToolPage({ kind }: { kind: ToolKind }) {
  const [date, setDate] = useState(""),
    [index, setIndex] = useState(0),
    [budget, setBudget] = useState("1000"),
    [name, setName] = useState(""),
    [detail, setDetail] = useState(""),
    [message, setMessage] = useState("");
  const days = useMemo(
    () =>
      date
        ? Math.max(0, differenceInCalendarDays(new Date(), parseISO(date)))
        : null,
    [date],
  );
  const config: Record<ToolKind, [string, string, ReactNode]> = {
    anniversary: [
      "Anniversary calculator",
      "Count the days and mark the moment worth planning for.",
      <CalendarDays />,
    ],
    days: [
      "Relationship-days counter",
      "Every ordinary day that became part of your story.",
      <Heart />,
    ],
    random: [
      "Random date idea",
      "One tap when you want spontaneity without a planning spiral.",
      <Sparkles />,
    ],
    budget: [
      "Budget date idea generator",
      "Thoughtful ideas that respect what you want to spend.",
      <IndianRupee />,
    ],
    message: [
      "Romantic message generator",
      "A warm first draft that still sounds human.",
      <MessageCircleHeart />,
    ],
  };
  const [title, description, icon] = config[kind];
  return (
    <>
      <Seo title={title} description={description} />
      <section className="surface-grid min-h-[70vh] py-14">
        <div className="container-app">
          <div className="mx-auto max-w-xl text-center">
            <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-wine text-white">
              {icon}
            </span>
            <h1 className="page-title mt-5">{title}</h1>
            <p className="mt-3 muted">{description}</p>
          </div>
          <Card className="mx-auto mt-8 max-w-xl">
            {kind === "anniversary" || kind === "days" ? (
              <>
                <Field
                  label="When did your story begin?"
                  type="date"
                  max={format(new Date(), "yyyy-MM-dd")}
                  value={date}
                  onChange={(event) => setDate(event.target.value)}
                />
                {days !== null ? (
                  <div
                    role="status"
                    className="mt-6 rounded-3xl bg-blush/40 p-6 text-center"
                  >
                    <p className="font-display text-4xl text-plum">
                      {days.toLocaleString("en-IN")}
                    </p>
                    <p className="mt-1 text-sm text-ink/60">
                      {kind === "anniversary"
                        ? "days of your story so far"
                        : "days of choosing each other"}
                    </p>
                  </div>
                ) : null}
              </>
            ) : null}
            {kind === "random" ? (
              <div className="text-center">
                <IdeaCard idea={ideas[index] ?? ideas[0]!} />
                <Button
                  className="mt-5"
                  onClick={() => setIndex((index + 1) % ideas.length)}
                >
                  Surprise me again
                </Button>
              </div>
            ) : null}
            {kind === "budget" ? (
              <>
                <Select
                  label="Total couple budget"
                  value={budget}
                  onChange={(event) => setBudget(event.target.value)}
                >
                  <option value="0">Free</option>
                  <option value="500">Under ₹500</option>
                  <option value="1000">₹500–₹1,000</option>
                  <option value="2000">₹1,000–₹2,000</option>
                  <option value="5000">₹2,000–₹5,000</option>
                </Select>
                <div className="mt-5 space-y-3">
                  {ideas
                    .filter((_, i) => i * 500 <= Number(budget))
                    .slice(-3)
                    .map((idea) => (
                      <div
                        key={idea.title}
                        className="rounded-2xl bg-blush/25 p-4"
                      >
                        <p className="font-semibold text-plum">
                          {idea.emoji} {idea.title}
                        </p>
                        <p className="text-xs text-ink/55">{idea.meta}</p>
                      </div>
                    ))}
                </div>
              </>
            ) : null}
            {kind === "message" ? (
              <>
                <Field
                  label="Their name (optional)"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
                <TextArea
                  className="mt-4"
                  label="A detail only you two share"
                  value={detail}
                  onChange={(event) => setDetail(event.target.value)}
                />
                <Button
                  className="mt-4 w-full"
                  onClick={() =>
                    setMessage(
                      `${name || "Love"}, ${detail ? `I keep thinking about ${detail.replace(/[.!]$/, "")}.` : "ordinary days feel warmer with you in them."} I’d choose more little moments with you, every time.`,
                    )
                  }
                >
                  Write a message
                </Button>
                {message ? (
                  <div
                    role="status"
                    className="mt-5 rounded-3xl bg-blush/35 p-5 font-display text-xl"
                  >
                    “{message}”
                  </div>
                ) : null}
              </>
            ) : null}
            <div className="mt-6 border-t border-plum/10 pt-5 text-center text-xs text-ink/50">
              Want to save it?{" "}
              <Link className="font-bold text-wine" to="/register">
                Create a free account →
              </Link>
            </div>
          </Card>
        </div>
      </section>
    </>
  );
}

const loginSchema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(8, "Use at least 8 characters"),
});
const registerSchema = loginSchema.extend({
  displayName: z.string().min(2, "Tell us what to call you"),
  consent: z.boolean().refine(Boolean, "Please agree to continue"),
});
type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

export function AccountActionPage({ kind }: { kind: "verify" | "reset" }) {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [token] = useState(
    () => new URLSearchParams(location.hash.slice(1)).get("token") ?? "",
  );
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  useEffect(() => {
    if (location.hash)
      window.history.replaceState(
        null,
        "",
        `${location.pathname}${location.search}`,
      );
  }, []);
  const mutation = useMutation({
    mutationFn: async () => {
      if (kind === "reset") return api.auth.resetPassword(token, password);
      const result = await api.auth.verifyEmail(token);
      try {
        setUser(await api.auth.me());
      } catch {
        // Verification links can be opened outside the signed-in browser tab.
      }
      return result;
    },
  });
  const resend = useMutation({
    mutationFn: api.auth.resendVerification,
  });
  const title =
    kind === "verify" ? "Verify your email" : "Choose a new password";
  if (!token)
    return (
      <AuthShell
        title="This link is incomplete."
        text="The secure token is missing. Request a fresh email and try again."
      >
        {kind === "verify" ? (
          <div className="space-y-3">
            <Button
              className="w-full"
              loading={resend.isPending}
              onClick={() => resend.mutate()}
            >
              Send a new verification email
            </Button>
            <p className="text-xs text-ink/55">
              This uses the email on your signed-in account. Sign in first if
              this link was opened in another browser.
            </p>
            <Link to="/login" className="btn-secondary w-full">
              Sign in
            </Link>
            {resend.isSuccess ? (
              <StatusBanner message={resend.data.detail} />
            ) : null}
            {resend.isError ? (
              <p role="alert" className="field-error">
                {errorMessage(resend.error)}
              </p>
            ) : null}
          </div>
        ) : (
          <Link to="/forgot-password" className="btn-primary w-full">
            Request a new link
          </Link>
        )}
      </AuthShell>
    );
  return (
    <AuthShell
      title={title}
      text={
        kind === "verify"
          ? "One final step keeps your account and invitations secure."
          : "Use at least eight characters and a password manager if you can."
      }
    >
      {mutation.isSuccess ? (
        <>
          <StatusBanner
            message={
              kind === "verify"
                ? "Email verified. Your account is ready."
                : "Password reset. Sign in with your new password."
            }
          />
          <Button
            className="mt-4 w-full"
            onClick={() =>
              navigate(
                kind === "verify" &&
                  sessionStorage.getItem("pmv-partner-invitation")
                  ? "/onboarding"
                  : "/login",
              )
            }
          >
            {kind === "verify" &&
            sessionStorage.getItem("pmv-partner-invitation")
              ? "Continue to your invitation"
              : "Continue to sign in"}
          </Button>
        </>
      ) : (
        <div className="space-y-4">
          {kind === "reset" ? (
            <>
              <Field
                label="New password"
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="new-password"
              />
              <Field
                label="Confirm new password"
                type="password"
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
                autoComplete="new-password"
              />
              {confirmation && confirmation !== password ? (
                <p className="field-error">Passwords do not match.</p>
              ) : null}
            </>
          ) : null}
          {mutation.isError ? (
            <p role="alert" className="field-error">
              {errorMessage(mutation.error)}
            </p>
          ) : null}
          <Button
            className="w-full"
            loading={mutation.isPending}
            disabled={
              kind === "reset" &&
              (password.length < 8 || password !== confirmation)
            }
            onClick={() => mutation.mutate()}
          >
            {kind === "verify" ? "Verify email" : "Reset password"}
          </Button>
          {kind === "verify" ? (
            <>
              <Button
                variant="secondary"
                className="w-full"
                loading={resend.isPending}
                onClick={() => resend.mutate()}
              >
                Send a fresh verification email
              </Button>
              {resend.isSuccess ? (
                <StatusBanner message={resend.data.detail} />
              ) : null}
              {resend.isError ? (
                <p role="alert" className="field-error">
                  {errorMessage(resend.error)}
                </p>
              ) : null}
            </>
          ) : null}
        </div>
      )}
    </AuthShell>
  );
}

export function AuthPage({ mode }: { mode: "login" | "register" | "forgot" }) {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sent, setSent] = useState(false);
  const login = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: isDemoMode ? "hello@example.com" : "",
      password: isDemoMode ? "valentine" : "",
    },
  });
  const register = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { displayName: "", email: "", password: "", consent: false },
  });
  const mutation = useMutation({
    mutationFn: (values: LoginValues | RegisterValues) =>
      mode === "register"
        ? api.auth.register({
            displayName: "displayName" in values ? values.displayName : "",
            email: values.email,
            password: values.password,
            termsPrivacyConsent: true,
          })
        : api.auth.login(values),
    onSuccess: (next) => {
      setUser(next);
      const state = location.state as { from?: string } | null;
      navigate(
        mode === "register"
          ? state?.from?.startsWith("/onboarding")
            ? state.from
            : "/onboarding"
          : (state?.from ?? "/app"),
      );
    },
  });
  if (user && mode !== "forgot")
    return (
      <Navigate to={user.hasCompletedOnboarding ? "/app" : "/onboarding"} />
    );
  if (mode === "forgot")
    return (
      <AuthShell
        title="Let’s get you back in."
        text="If an account exists, we’ll send a time-limited reset link."
      >
        {sent ? (
          <StatusBanner message="Check your inbox. We show this message whether or not the address is registered." />
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const email = new FormData(event.currentTarget).get("email");
              api.auth.forgot(String(email)).finally(() => setSent(true));
            }}
            className="space-y-4"
          >
            <Field name="email" required type="email" label="Email" />
            <Button className="w-full">Send reset link</Button>
          </form>
        )}
      </AuthShell>
    );
  if (mode === "login")
    return (
      <AuthShell
        title="Your plans are waiting."
        text="Sign in to pick up where you left off."
      >
        <form
          onSubmit={login.handleSubmit((values) => mutation.mutate(values))}
          className="space-y-4"
        >
          <Field
            label="Email"
            type="email"
            error={login.formState.errors.email?.message}
            {...login.register("email")}
          />
          <Field
            label="Password"
            type="password"
            error={login.formState.errors.password?.message}
            {...login.register("password")}
          />
          <Link
            className="block text-right text-sm font-bold text-wine"
            to="/forgot-password"
          >
            Forgot password?
          </Link>
          {mutation.isError ? (
            <p role="alert" className="field-error">
              {errorMessage(mutation.error)}
            </p>
          ) : null}
          <Button loading={mutation.isPending} className="w-full">
            Sign in
          </Button>
        </form>
        <p className="mt-6 text-center text-sm">
          New here?{" "}
          <Link
            className="font-bold text-wine"
            to="/register"
            state={location.state}
          >
            Create your space
          </Link>
        </p>
      </AuthShell>
    );
  return (
    <AuthShell
      title="Create your own little corner."
      text="Plan alone now and invite a partner whenever it feels right."
    >
      <form
        onSubmit={register.handleSubmit((values) => mutation.mutate(values))}
        className="space-y-4"
      >
        <Field
          label="What should we call you?"
          error={register.formState.errors.displayName?.message}
          {...register.register("displayName")}
        />
        <Field
          label="Email"
          type="email"
          error={register.formState.errors.email?.message}
          {...register.register("email")}
        />
        <Field
          label="Password"
          type="password"
          hint="At least 8 characters"
          error={register.formState.errors.password?.message}
          {...register.register("password")}
        />
        <label className="flex items-start gap-3 text-sm">
          <input
            className="mt-1"
            type="checkbox"
            {...register.register("consent")}
          />
          <span>
            I agree to the current{" "}
            <Link className="font-bold text-wine" to="/terms" target="_blank">
              terms
            </Link>{" "}
            and{" "}
            <Link className="font-bold text-wine" to="/privacy" target="_blank">
              privacy policy
            </Link>
            .
          </span>
        </label>
        {register.formState.errors.consent ? (
          <p className="field-error">
            {register.formState.errors.consent.message}
          </p>
        ) : null}
        {mutation.isError ? (
          <p role="alert" className="field-error">
            {errorMessage(mutation.error)}
          </p>
        ) : null}
        <Button loading={mutation.isPending} className="w-full">
          Create my space
        </Button>
      </form>
    </AuthShell>
  );
}
function AuthShell({
  title,
  text,
  children,
}: {
  title: string;
  text: string;
  children: ReactNode;
}) {
  return (
    <>
      <Seo title={title} description={text} noIndex />
      <section className="container-app py-12">
        <div className="mx-auto max-w-md rounded-4xl border border-plum/10 bg-white p-6 shadow-lift sm:p-8">
          <p className="eyebrow">
            <Sparkles className="size-3" />
            Welcome
          </p>
          <h1 className="font-display text-3xl">{title}</h1>
          <p className="mt-2 muted">{text}</p>
          <div className="mt-7">{children}</div>
        </div>
      </section>
    </>
  );
}
