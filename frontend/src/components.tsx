import * as Dialog from "@radix-ui/react-dialog";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertCircle,
  Bell,
  BookHeart,
  CalendarHeart,
  Camera,
  Check,
  ChevronDown,
  CircleUserRound,
  Compass,
  CreditCard,
  Heart,
  HeartHandshake,
  Home,
  Inbox,
  LoaderCircle,
  LogOut,
  Menu,
  Plus,
  Settings,
  Sparkles,
  WandSparkles,
  X,
} from "lucide-react";
import {
  createContext,
  forwardRef,
  useCallback,
  useContext,
  useEffect,
  useId,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import {
  Link,
  Navigate,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { api, errorMessage } from "./api";
import type { User } from "./types";

export const cn = (...values: Array<string | false | null | undefined>) =>
  values.filter(Boolean).join(" ");

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  loading?: boolean;
};
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    { variant = "primary", loading, className, disabled, children, ...props },
    ref,
  ) {
    return (
      <button
        ref={ref}
        disabled={disabled || loading}
        className={cn(
          variant === "primary" && "btn-primary",
          variant === "secondary" && "btn-secondary",
          variant === "ghost" && "btn-ghost",
          variant === "danger" && "btn-danger",
          className,
        )}
        {...props}
      >
        {loading ? (
          <LoaderCircle aria-hidden className="size-4 animate-spin" />
        ) : null}
        {children}
      </button>
    );
  },
);
export function Card({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={cn("card", className)}>{children}</div>;
}
export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  /** Use "inverse" on dark (plum) surfaces; the other tones assume a light background. */
  tone?: "neutral" | "success" | "coral" | "warning" | "inverse";
}) {
  return (
    <span
      className={cn(
        "relative inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold",
        tone === "success" && "bg-emerald-50 text-emerald-700",
        tone === "coral" && "bg-coral/10 text-wine",
        tone === "inverse" &&
          "bg-white/15 text-white ring-1 ring-inset ring-white/25",
        tone === "warning" && "bg-amber-50 text-amber-800",
        tone === "neutral" && "bg-plum/5 text-plum",
      )}
    >
      {children}
    </span>
  );
}

type FieldProps = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
};
export const Field = forwardRef<HTMLInputElement, FieldProps>(function Field(
  { label, error, hint, id, className, ...props },
  ref,
) {
  const generated = useId(),
    fieldId = id ?? generated,
    desc = error || hint ? `${fieldId}-help` : undefined;
  return (
    <label className="block" htmlFor={fieldId}>
      <span className="label">{label}</span>
      <input
        ref={ref}
        id={fieldId}
        className={cn("field", error && "border-red-400", className)}
        aria-invalid={Boolean(error)}
        aria-describedby={desc}
        {...props}
      />
      {error ? (
        <span id={desc} className="field-error">
          {error}
        </span>
      ) : hint ? (
        <span id={desc} className="mt-1.5 block text-xs text-ink/55">
          {hint}
        </span>
      ) : null}
    </label>
  );
});
type TextProps = TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label: string;
  error?: string;
  hint?: string;
};
export const TextArea = forwardRef<HTMLTextAreaElement, TextProps>(
  function TextArea({ label, error, hint, id, className, ...props }, ref) {
    const generated = useId(),
      fieldId = id ?? generated;
    return (
      <label className="block" htmlFor={fieldId}>
        <span className="label">{label}</span>
        <textarea
          ref={ref}
          id={fieldId}
          className={cn(
            "field min-h-28 resize-y",
            error && "border-red-400",
            className,
          )}
          aria-invalid={Boolean(error)}
          {...props}
        />
        {error ? (
          <span className="field-error">{error}</span>
        ) : hint ? (
          <span className="mt-1.5 block text-xs text-ink/55">{hint}</span>
        ) : null}
      </label>
    );
  },
);
type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
  error?: string;
};
export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  function Select({ label, error, id, children, ...props }, ref) {
    const generated = useId(),
      fieldId = id ?? generated;
    return (
      <label className="block" htmlFor={fieldId}>
        <span className="label">{label}</span>
        <select
          ref={ref}
          id={fieldId}
          className="field appearance-none"
          aria-invalid={Boolean(error)}
          {...props}
        >
          {children}
        </select>
        {error ? <span className="field-error">{error}</span> : null}
      </label>
    );
  },
);
export function ChoiceChip({
  selected,
  onClick,
  children,
}: {
  selected: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={cn("chip", selected && "chip-active")}
    >
      {selected ? <Check aria-hidden className="size-3.5" /> : null}
      {children}
    </button>
  );
}
export function Toggle({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  description?: string;
}) {
  return (
    <label className="flex min-h-14 cursor-pointer items-center justify-between gap-4 rounded-2xl border border-plum/10 bg-white px-4 py-3">
      <span>
        <span className="block text-sm font-semibold text-plum">{label}</span>
        {description ? (
          <span className="mt-0.5 block text-xs text-ink/55">
            {description}
          </span>
        ) : null}
      </span>
      <input
        className="peer sr-only"
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span
        aria-hidden
        className="relative h-7 w-12 shrink-0 rounded-full bg-ink/15 transition peer-focus-visible:ring-4 peer-focus-visible:ring-coral/30 peer-checked:bg-wine"
      >
        <span className="absolute left-1 top-1 size-5 rounded-full bg-white shadow transition peer-checked:translate-x-5" />
      </span>
    </label>
  );
}
export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <header className="mb-7 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        {eyebrow ? (
          <p className="eyebrow">
            <Sparkles aria-hidden className="size-3.5" />
            {eyebrow}
          </p>
        ) : null}
        <h1 className="page-title">{title}</h1>
        {description ? (
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink/60 sm:text-base">
            {description}
          </p>
        ) : null}
      </div>
      {action}
    </header>
  );
}
export function LoadingSkeleton({ cards = 3 }: { cards?: number }) {
  return (
    <div
      aria-label="Loading"
      role="status"
      className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
    >
      <span className="sr-only">Loading content</span>
      {Array.from({ length: cards }, (_, i) => (
        <div key={i} className="card animate-pulse">
          <div className="h-4 w-24 rounded bg-plum/10" />
          <div className="mt-5 h-8 w-4/5 rounded bg-plum/10" />
          <div className="mt-3 h-3 w-full rounded bg-plum/5" />
          <div className="mt-2 h-3 w-2/3 rounded bg-plum/5" />
        </div>
      ))}
    </div>
  );
}
export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="rounded-4xl border border-dashed border-wine/20 bg-white/60 px-5 py-12 text-center">
      <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-blush/60 text-wine">
        <Inbox aria-hidden className="size-6" />
      </span>
      <h2 className="mt-4 font-display text-2xl text-plum">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-ink/60">
        {description}
      </p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}
export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-3xl border border-red-200 bg-red-50 p-5 text-red-900"
    >
      <div className="flex gap-3">
        <AlertCircle aria-hidden className="mt-0.5 size-5 shrink-0" />
        <div>
          <h2 className="font-sans text-base font-bold text-red-900">
            We hit a snag
          </h2>
          <p className="mt-1 text-sm text-red-800">{message}</p>
          {onRetry ? (
            <Button className="mt-4" variant="secondary" onClick={onRetry}>
              Try again
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
export function StatusBanner({ message }: { message: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-2xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-800"
    >
      {message}
    </div>
  );
}
export function Modal({
  open,
  onOpenChange,
  title,
  description,
  children,
}: {
  open: boolean;
  onOpenChange: (value: boolean) => void;
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-plum/45 backdrop-blur-sm" />
        <Dialog.Content className="fixed inset-x-3 bottom-3 z-50 max-h-[90vh] overflow-y-auto rounded-4xl bg-cream p-5 shadow-lift sm:left-1/2 sm:top-1/2 sm:bottom-auto sm:max-w-lg sm:-translate-x-1/2 sm:-translate-y-1/2 sm:p-7">
          <Dialog.Title className="font-display text-2xl font-semibold text-plum">
            {title}
          </Dialog.Title>
          {description ? (
            <Dialog.Description className="mt-1 text-sm text-ink/60">
              {description}
            </Dialog.Description>
          ) : null}
          <Dialog.Close asChild>
            <button
              aria-label="Close dialog"
              className="absolute right-4 top-4 grid size-10 place-items-center rounded-full text-ink/60 hover:bg-white"
            >
              <X aria-hidden className="size-5" />
            </button>
          </Dialog.Close>
          <div className="mt-5">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function ConfirmationDialog({
  open,
  onOpenChange,
  title,
  description,
  onConfirm,
  dangerous,
}: {
  open: boolean;
  onOpenChange: (value: boolean) => void;
  title: string;
  description: string;
  onConfirm: () => void;
  dangerous?: boolean;
}) {
  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={description}
    >
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={() => onOpenChange(false)}>
          Cancel
        </Button>
        <Button
          variant={dangerous ? "danger" : "primary"}
          onClick={() => {
            onConfirm();
            onOpenChange(false);
          }}
        >
          Confirm
        </Button>
      </div>
    </Modal>
  );
}
export function PhotoUploader({
  onFiles,
}: {
  onFiles: (files: File[]) => void;
}) {
  const [previews, setPreviews] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [processing, setProcessing] = useState(false);
  useEffect(
    () => () => previews.forEach((url) => URL.revokeObjectURL(url)),
    [previews],
  );
  const prepareImage = async (file: File) => {
    let source: CanvasImageSource;
    let width: number;
    let height: number;
    let cleanup: () => void = () => {};
    try {
      if (typeof createImageBitmap === "function") {
        const bitmap = await createImageBitmap(file);
        source = bitmap;
        width = bitmap.width;
        height = bitmap.height;
        cleanup = () => bitmap.close();
      } else {
        const objectUrl = URL.createObjectURL(file);
        const image = new Image();
        await new Promise<void>((resolve, reject) => {
          image.onload = () => resolve();
          image.onerror = () => reject(new Error("Image could not be decoded"));
          image.src = objectUrl;
        });
        source = image;
        width = image.naturalWidth;
        height = image.naturalHeight;
        cleanup = () => URL.revokeObjectURL(objectUrl);
      }
      const scale = Math.min(1, 2048 / Math.max(width, height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Image processing is unavailable");
      context.drawImage(source, 0, 0, canvas.width, canvas.height);
      const type = file.type === "image/png" ? "image/webp" : "image/jpeg";
      const blob = await new Promise<Blob>((resolve, reject) =>
        canvas.toBlob(
          (value) =>
            value ? resolve(value) : reject(new Error("Compression failed")),
          type,
          0.82,
        ),
      );
      const baseName = file.name.replace(/\.[^.]+$/, "") || "memory";
      return new File(
        [blob],
        `${baseName}.${type === "image/webp" ? "webp" : "jpg"}`,
        { type, lastModified: Date.now() },
      );
    } finally {
      cleanup();
    }
  };
  return (
    <div>
      <label className="flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed border-wine/20 bg-white/60 p-5 text-center">
        <Camera aria-hidden className="size-6 text-wine" />
        <span className="mt-2 text-sm font-bold text-plum">Add photos</span>
        <span className="mt-1 text-xs text-ink/50">
          JPG, PNG or WebP · up to 8 MB
        </span>
        {processing ? (
          <span className="mt-2 text-xs font-semibold text-wine">
            Optimising photos…
          </span>
        ) : null}
        <input
          className="sr-only"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          onChange={async (event) => {
            const selected = Array.from(event.target.files ?? []);
            const acceptedTypes = new Set([
              "image/jpeg",
              "image/png",
              "image/webp",
            ]);
            const eligible = selected.filter(
              (file) =>
                acceptedTypes.has(file.type) && file.size <= 8 * 1024 * 1024,
            );
            const rejected = selected.length - eligible.length;
            const limited = eligible.slice(0, 8);
            const extra = Math.max(0, eligible.length - limited.length);
            setProcessing(Boolean(limited.length));
            const prepared = await Promise.all(
              limited.map(async (file) => {
                try {
                  return await prepareImage(file);
                } catch {
                  return file;
                }
              }),
            );
            setPreviews(prepared.map((file) => URL.createObjectURL(file)));
            onFiles(prepared);
            setProcessing(false);
            setNotice(
              rejected || extra
                ? `${rejected + extra} photo${rejected + extra === 1 ? " was" : "s were"} skipped because only JPG, PNG or WebP files up to 8 MB are accepted, with a maximum of eight.`
                : prepared.length
                  ? `${prepared.length} photo${prepared.length === 1 ? "" : "s"} optimised for a faster, metadata-free upload.`
                  : "No photos selected.",
            );
            event.target.value = "";
          }}
        />
      </label>
      {notice ? (
        <p
          className="mt-2 text-xs text-ink/60"
          role="status"
          aria-live="polite"
        >
          {notice}
        </p>
      ) : null}
      {previews.length ? (
        <div className="mt-3 grid grid-cols-4 gap-2">
          {previews.map((src) => (
            <img
              key={src}
              src={src}
              alt="Selected memory preview"
              className="aspect-square rounded-xl object-cover"
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

type AuthValue = {
  user: User | null;
  isLoading: boolean;
  setUser: (user: User | null) => void;
};
const AuthContext = createContext<AuthValue | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["me"],
    queryFn: ({ signal }) => api.auth.me(signal),
    retry: false,
    staleTime: 300_000,
  });
  const setUser = useCallback(
    (user: User | null) => {
      void client.cancelQueries({
        predicate: (query) => query.queryKey[0] !== "me",
      });
      client.removeQueries({
        predicate: (query) => query.queryKey[0] !== "me",
      });
      client.setQueryData<User | null>(["me"], user);
      if (!user) {
        sessionStorage.removeItem("pmv-onboarding");
        sessionStorage.removeItem("pmv-plan-draft");
      }
    },
    [client],
  );
  useEffect(() => {
    const expired = () => setUser(null);
    window.addEventListener("pmv:auth-expired", expired);
    return () => window.removeEventListener("pmv:auth-expired", expired);
  }, [setUser]);
  return (
    <AuthContext.Provider
      value={{ user: query.data ?? null, isLoading: query.isLoading, setUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
export function ProtectedRoute() {
  const { user, isLoading } = useAuth();
  const location = useLocation();
  if (isLoading)
    return (
      <main className="container-app py-20">
        <LoadingSkeleton cards={2} />
      </main>
    );
  if (!user)
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: `${location.pathname}${location.search}${location.hash}`,
        }}
      />
    );
  if (!user.hasCompletedOnboarding && location.pathname !== "/onboarding")
    return <Navigate to="/onboarding" replace />;
  return <Outlet />;
}

export function Seo({
  title,
  description,
  noIndex,
}: {
  title: string;
  description: string;
  noIndex?: boolean;
}) {
  const { pathname } = useLocation();
  useEffect(() => {
    const site = import.meta.env.VITE_SITE_URL ?? "https://planmyvalentine.app",
      fullTitle = title.includes("PlanMyValentine")
        ? title
        : `${title} · PlanMyValentine`;
    document.title = fullTitle;
    const values: Array<[string, string, string]> = [
      ["name", "description", description],
      ["property", "og:title", fullTitle],
      ["property", "og:description", description],
      ["property", "og:image", `${site}/og.png`],
      ["property", "og:url", `${site}${pathname}`],
      ["name", "twitter:card", "summary_large_image"],
      ["name", "twitter:image", `${site}/og.png`],
      ["name", "robots", noIndex ? "noindex,nofollow" : "index,follow"],
    ];
    values.forEach(([kind, key, content]) => {
      let meta = document.head.querySelector<HTMLMetaElement>(
        `meta[${kind}="${key}"]`,
      );
      if (!meta) {
        meta = document.createElement("meta");
        meta.setAttribute(kind, key);
        document.head.appendChild(meta);
      }
      meta.content = content;
    });
    let canonical = document.head.querySelector<HTMLLinkElement>(
      'link[rel="canonical"]',
    );
    if (!canonical) {
      canonical = document.createElement("link");
      canonical.rel = "canonical";
      document.head.appendChild(canonical);
    }
    canonical.href = `${site}${pathname}`;
  }, [description, noIndex, pathname, title]);
  return null;
}

export function Brand({
  compact = false,
  light = false,
}: {
  compact?: boolean;
  light?: boolean;
}) {
  return (
    <Link
      to="/"
      className={cn(
        "inline-flex items-center gap-2 font-bold tracking-[-.02em]",
        light ? "text-white" : "text-plum",
      )}
      aria-label="PlanMyValentine home"
    >
      <span
        className={cn(
          "grid size-9 place-items-center rounded-xl",
          light ? "bg-white/15" : "bg-wine text-white",
        )}
      >
        <HeartHandshake aria-hidden className="size-5" />
      </span>
      {compact ? null : <span>PlanMyValentine</span>}
    </Link>
  );
}
const publicLinks = [
  ["How it works", "/how-it-works"],
  ["Features", "/features"],
  ["Date ideas", "/date-ideas"],
  ["Pricing", "/pricing"],
] as const;
export function PublicNavbar() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();
  return (
    <header className="sticky top-0 z-40 border-b border-plum/5 bg-cream/90 backdrop-blur-xl">
      <div className="container-app flex h-[4.5rem] items-center justify-between">
        <Brand />
        <nav
          aria-label="Main navigation"
          className="hidden items-center md:flex"
        >
          {publicLinks.map(([label, to]) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  "rounded-full px-4 py-2 text-sm font-semibold text-ink/65 hover:bg-white hover:text-wine",
                  isActive && "bg-white text-wine",
                )
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="hidden items-center gap-2 md:flex">
          {user ? (
            <Link to="/app" className="btn-primary">
              Open your space
            </Link>
          ) : (
            <>
              <Link to="/login" className="btn-ghost">
                Sign in
              </Link>
              <Link to="/register" className="btn-primary">
                Start planning
              </Link>
            </>
          )}
        </div>
        <button
          onClick={() => setOpen(!open)}
          className="grid size-11 place-items-center rounded-full bg-white text-plum md:hidden"
          aria-expanded={open}
          aria-label="Toggle navigation"
        >
          {open ? <X /> : <Menu />}
        </button>
      </div>
      <AnimatePresence>
        {open ? (
          <motion.nav
            initial={{ height: 0 }}
            animate={{ height: "auto" }}
            exit={{ height: 0 }}
            className="overflow-hidden border-t border-plum/5 bg-cream md:hidden"
          >
            <div className="container-app flex flex-col py-4">
              {publicLinks.map(([label, to]) => (
                <Link
                  key={to}
                  to={to}
                  onClick={() => setOpen(false)}
                  className="rounded-2xl px-4 py-3 font-semibold text-plum"
                >
                  {label}
                </Link>
              ))}
              <Link
                to={user ? "/app" : "/register"}
                className="btn-primary mt-2"
              >
                {user ? "Open app" : "Join free"}
              </Link>
            </div>
          </motion.nav>
        ) : null}
      </AnimatePresence>
    </header>
  );
}
const appLinks = [
  { label: "Today", to: "/app", icon: Home, end: true },
  { label: "Plans", to: "/app/plans", icon: CalendarHeart },
  { label: "Match", to: "/app/match", icon: Sparkles },
  { label: "Invitations", to: "/app/invitations", icon: WandSparkles },
  { label: "Milestones", to: "/app/milestones", icon: Compass },
  { label: "Memories", to: "/app/memories", icon: BookHeart },
];
function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-plum p-5 text-white lg:flex">
      <Brand light />
      <Link
        to="/app/plans/new"
        className="mt-8 flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-coral px-4 font-bold text-plum"
      >
        <Plus className="size-4" />
        Plan something
      </Link>
      <nav className="mt-7 space-y-1">
        {appLinks.map(({ label, to, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                "flex min-h-11 items-center gap-3 rounded-2xl px-3 text-sm font-semibold text-white/70 hover:bg-white/10",
                isActive && "bg-white/15 text-white",
              )
            }
          >
            <Icon className="size-5" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto">
        <NavLink
          to="/app/subscription"
          className="flex min-h-11 items-center gap-3 rounded-2xl px-3 text-sm font-semibold text-white/70"
        >
          <CreditCard className="size-5" />
          Subscription
        </NavLink>
        <NavLink
          to="/app/settings"
          className="flex min-h-11 items-center gap-3 rounded-2xl px-3 text-sm font-semibold text-white/70"
        >
          <Settings className="size-5" />
          Settings
        </NavLink>
      </div>
    </aside>
  );
}
function BottomNav() {
  const items = [appLinks[0]!, appLinks[1]!, appLinks[2]!, appLinks[5]!];
  return (
    <nav className="safe-bottom fixed inset-x-0 bottom-0 z-40 border-t border-plum/10 bg-white/95 px-2 pt-2 lg:hidden">
      <div className="mx-auto grid max-w-md grid-cols-5">
        {items.slice(0, 2).map(({ label, to, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                "flex min-h-12 flex-col items-center justify-center gap-1 text-[10px] font-bold text-ink/50",
                isActive && "text-wine",
              )
            }
          >
            <Icon className="size-5" />
            {label}
          </NavLink>
        ))}
        <Link
          to="/app/plans/new"
          aria-label="Create plan"
          className="mx-auto -mt-7 grid size-14 place-items-center rounded-full bg-wine text-white shadow-lg"
        >
          <Plus />
        </Link>
        {items.slice(2).map(({ label, to, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                "flex min-h-12 flex-col items-center justify-center gap-1 text-[10px] font-bold text-ink/50",
                isActive && "text-wine",
              )
            }
          >
            <Icon className="size-5" />
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
export function AppShell() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const logout = useMutation({
    mutationFn: api.auth.logout,
    onSuccess: () => {
      setUser(null);
      navigate("/");
    },
  });
  return (
    <div className="min-h-screen lg:pl-64">
      <Sidebar />
      <header className="sticky top-0 z-20 border-b border-plum/5 bg-cream/90 backdrop-blur">
        <div className="container-app flex h-16 items-center justify-between lg:justify-end">
          <div className="lg:hidden">
            <Brand compact />
          </div>
          <div className="flex gap-2">
            <button
              aria-label="Notifications"
              className="relative grid size-11 place-items-center rounded-full border border-plum/10 bg-white"
            >
              <Bell className="size-5" />
              <span className="absolute right-2 top-2 size-2 rounded-full bg-coral" />
            </button>
            <DropdownMenu.Root>
              <DropdownMenu.Trigger asChild>
                <button
                  aria-label={
                    user?.displayName
                      ? `${user.displayName} – account menu`
                      : "Account menu"
                  }
                  className="flex min-h-11 items-center gap-2 rounded-full border border-plum/10 bg-white py-1.5 pl-1.5 pr-3 text-sm font-semibold"
                >
                  <span className="grid size-8 place-items-center rounded-full bg-blush">
                    <CircleUserRound className="size-5" />
                  </span>
                  <span className="hidden sm:inline">{user?.displayName}</span>
                  <ChevronDown className="size-4" />
                </button>
              </DropdownMenu.Trigger>
              <DropdownMenu.Portal>
                <DropdownMenu.Content
                  sideOffset={8}
                  align="end"
                  className="z-50 min-w-52 rounded-2xl border border-plum/10 bg-white p-2 shadow-lift"
                >
                  <DropdownMenu.Item asChild>
                    <Link
                      to="/app/preferences"
                      className="flex min-h-10 items-center gap-2 rounded-xl px-3 text-sm font-semibold outline-none hover:bg-blush/30"
                    >
                      <Heart className="size-4" />
                      Preferences
                    </Link>
                  </DropdownMenu.Item>
                  <DropdownMenu.Item asChild>
                    <Link
                      to="/app/settings"
                      className="flex min-h-10 items-center gap-2 rounded-xl px-3 text-sm font-semibold outline-none hover:bg-blush/30"
                    >
                      <Settings className="size-4" />
                      Settings
                    </Link>
                  </DropdownMenu.Item>
                  <DropdownMenu.Separator className="my-1 h-px bg-plum/10" />
                  <DropdownMenu.Item asChild>
                    <button
                      onClick={() => logout.mutate()}
                      disabled={logout.isPending}
                      className="flex min-h-10 w-full items-center gap-2 rounded-xl px-3 text-sm font-semibold text-red-700"
                    >
                      <LogOut className="size-4" />
                      Sign out
                    </button>
                  </DropdownMenu.Item>
                </DropdownMenu.Content>
              </DropdownMenu.Portal>
            </DropdownMenu.Root>
          </div>
        </div>
      </header>
      <main id="main-content" className="container-app pb-28 pt-6 lg:pb-12">
        {logout.isError ? (
          <p
            className="mb-4 rounded-2xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-800"
            role="alert"
          >
            Sign out was not completed: {errorMessage(logout.error)} Please
            retry while you are online.
          </p>
        ) : null}
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <Outlet />
        </motion.div>
      </main>
      <BottomNav />
    </div>
  );
}
export function PublicLayout() {
  return (
    <div className="min-h-screen">
      <a href="#main-content" className="sr-only focus:not-sr-only">
        Skip to content
      </a>
      <PublicNavbar />
      <main id="main-content">
        <Outlet />
      </main>
      <footer className="border-t border-plum/10 bg-white/60">
        <div className="container-app grid gap-7 py-10 md:grid-cols-3">
          <div>
            <Brand />
            <p className="mt-3 text-sm text-ink/55">
              Private, thoughtful planning for every kind of couple.
            </p>
          </div>
          <div className="grid gap-2 text-sm">
            <Link to="/about">About</Link>
            <Link to="/contact">Contact</Link>
            <Link to="/date-ideas">Date ideas</Link>
          </div>
          <div className="grid gap-2 text-sm">
            <Link to="/privacy">Privacy</Link>
            <Link to="/terms">Terms</Link>
            <Link to="/data-deletion">Data deletion</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
