import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import {
  AppShell,
  LoadingSkeleton,
  ProtectedRoute,
  PublicLayout,
} from "./components";

const Home = lazy(() =>
  import("./PublicPages").then((m) => ({ default: m.HomePage })),
);
const Marketing = lazy(() =>
  import("./PublicPages").then((m) => ({ default: m.MarketingPage })),
);
const Tool = lazy(() =>
  import("./PublicPages").then((m) => ({ default: m.ToolPage })),
);
const Auth = lazy(() =>
  import("./PublicPages").then((m) => ({ default: m.AuthPage })),
);
const AccountAction = lazy(() =>
  import("./PublicPages").then((m) => ({ default: m.AccountActionPage })),
);
const Onboarding = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.OnboardingPage })),
);
const Dashboard = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.DashboardPage })),
);
const Plans = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.PlansPage })),
);
const Wizard = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.PlanWizardPage })),
);
const Plan = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.PlanDetailPage })),
);
const MatchHub = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.MatchHubV2Page })),
);
const Match = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.MatchSessionV2Page })),
);
const Invitations = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.InvitationsPage })),
);
const InvitationBuilder = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.InvitationBuilderPage })),
);
const PublicInvitation = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.PublicInvitationPage })),
);
const Milestones = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.MilestonesPage })),
);
const Memories = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.MemoriesPage })),
);
const Memory = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.MemoryDetailPage })),
);
const Preferences = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.PreferencesPage })),
);
const Settings = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.SettingsPage })),
);
const Subscription = lazy(() =>
  import("./AppPages").then((m) => ({ default: m.SubscriptionPage })),
);

function Fallback() {
  return (
    <main className="container-app py-20">
      <LoadingSkeleton cards={2} />
    </main>
  );
}
export default function App() {
  return (
    <Suspense fallback={<Fallback />}>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<Home />} />
          <Route path="features" element={<Marketing kind="features" />} />
          <Route path="how-it-works" element={<Marketing kind="how" />} />
          <Route path="pricing" element={<Marketing kind="pricing" />} />
          <Route path="date-ideas" element={<Marketing kind="ideas" />} />
          <Route path="date-ideas/:city" element={<Marketing kind="ideas" />} />
          <Route path="about" element={<Marketing kind="about" />} />
          <Route path="contact" element={<Marketing kind="contact" />} />
          <Route path="privacy" element={<Marketing kind="privacy" />} />
          <Route path="terms" element={<Marketing kind="terms" />} />
          <Route path="data-deletion" element={<Marketing kind="deletion" />} />
          <Route
            path="tools/anniversary-calculator"
            element={<Tool kind="anniversary" />}
          />
          <Route
            path="tools/relationship-days"
            element={<Tool kind="days" />}
          />
          <Route path="tools/random-date" element={<Tool kind="random" />} />
          <Route path="tools/budget-date" element={<Tool kind="budget" />} />
          <Route
            path="tools/romantic-message"
            element={<Tool kind="message" />}
          />
          <Route path="login" element={<Auth mode="login" />} />
          <Route path="register" element={<Auth mode="register" />} />
          <Route path="forgot-password" element={<Auth mode="forgot" />} />
          <Route
            path="verify-email"
            element={<AccountAction kind="verify" />}
          />
          <Route
            path="reset-password"
            element={<AccountAction kind="reset" />}
          />
        </Route>
        <Route path="invite/:token" element={<PublicInvitation />} />
        <Route element={<ProtectedRoute />}>
          <Route path="onboarding" element={<Onboarding />} />
          <Route path="app" element={<AppShell />}>
            <Route index element={<Dashboard />} />
            <Route path="plans" element={<Plans />} />
            <Route path="plans/new" element={<Wizard />} />
            <Route path="plans/:planId" element={<Plan />} />
            <Route path="plans/:planId/edit" element={<Plan />} />
            <Route path="match" element={<MatchHub />} />
            <Route path="match/:sessionId" element={<Match />} />
            <Route path="invitations" element={<Invitations />} />
            <Route path="invitations/new" element={<InvitationBuilder />} />
            <Route path="milestones" element={<Milestones />} />
            <Route path="memories" element={<Memories />} />
            <Route path="memories/:memoryId" element={<Memory />} />
            <Route path="preferences" element={<Preferences />} />
            <Route path="settings" element={<Settings />} />
            <Route path="subscription" element={<Subscription />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
