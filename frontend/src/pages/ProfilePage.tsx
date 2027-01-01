import { Moon, Sun, Trash2, type LucideIcon } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { useChangePassword, useDeleteAccount, useProfile, useUpdateProfile } from "../api/account";
import { toApiError } from "../api/errors";
import type { ExperienceLevel, Profile } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ConfirmEmailNotice } from "../components/ConfirmEmailNotice";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { focusFirstError, SelectField, TextField } from "../components/Field";
import { Alert, Button, Card, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";
import { EXPERIENCE_LEVELS, formatDate } from "../utils/format";
import { setTheme, useTheme, type Theme } from "../utils/theme";
import { checkLength, checkNewPassword, checkRequired, collectErrors } from "../utils/validation";

export default function ProfilePage() {
  const profile = useProfile();
  return (
    <>
      <PageHeader title="Profile and settings" intro={profile.data && `Member since ${formatDate(profile.data.date_joined)}`} />
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="min-w-0 space-y-5 lg:col-span-7">
          <Card title="Your details">
            {profile.error && !profile.data && <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />}
            {profile.isPending && <Loading />}
            {profile.data && <ProfileForm profile={profile.data} />}
          </Card>
          <Card title="Change your password">
            <PasswordForm />
          </Card>
        </div>
        <div className="min-w-0 space-y-5 lg:col-span-5">
          <Card title="Appearance">
            <ThemeChoice />
          </Card>
          <Card title="Your data">
            <p className="text-ink-2">
              Read <TextLink to="/privacy">what we keep and who can see it</TextLink>, and the <TextLink to="/terms">terms of use</TextLink>.
            </p>
          </Card>
          <Card title="Delete your account">
            <DeleteAccount />
          </Card>
        </div>
      </div>
    </>
  );
}

const THEMES: { value: Theme; label: string; icon: LucideIcon }[] = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
];

function ThemeChoice() {
  const theme = useTheme();
  return (
    <fieldset>
      <legend className="mb-2.5 text-sm text-ink-2">Kept in this browser only.</legend>
      <div className="grid grid-cols-2 gap-2.5">
        {THEMES.map(({ value, label, icon: Icon }) => (
          <label key={value} className="flex min-h-13 cursor-pointer items-center gap-2.5 rounded-xl border border-line px-3.5 font-semibold transition-colors hover:bg-sunken has-checked:border-pine has-checked:bg-mist has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-pine">
            <input type="radio" name="theme" checked={theme === value} onChange={() => setTheme(value)} className="size-4 shrink-0 accent-pine outline-none" />
            <Icon aria-hidden="true" className="size-5" strokeWidth={1.75} />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function ProfileForm({ profile }: { profile: Profile }) {
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState({
    first_name: profile.first_name,
    last_name: profile.last_name,
    target_title: profile.target_title ?? "",
  });
  const [level, setLevel] = useState<ExperienceLevel>(profile.experience_level);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const update = useUpdateProfile();

  const bind = (name: keyof typeof values) => ({
    value: values[name],
    onChange: (event: { target: { value: string } }) => {
      update.reset(); // "Saved" is no longer true.
      setValues({ ...values, [name]: event.target.value });
    },
    error: errors[name],
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = collectErrors({
      first_name: checkLength(values.first_name, 150),
      last_name: checkLength(values.last_name, 150),
      target_title: checkLength(values.target_title, 150),
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    update.mutate({ ...values, experience_level: level }, {
      onError: (error) => {
        setErrors(toApiError(error).fieldErrors);
        if (form.current) focusFirstError(form.current);
      },
    });
  }

  return (
    <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
      <TextField label="Email" value={profile.email} readOnly hint="The email address cannot be changed." />
      <ConfirmEmailNotice profile={profile} />
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="First name" autoComplete="given-name" {...bind("first_name")} />
        <TextField label="Last name" autoComplete="family-name" {...bind("last_name")} />
      </div>
      <TextField label="Target job title" {...bind("target_title")} />
      <SelectField
        label="Experience level" value={level} error={errors.experience_level}
        hint="The target title and level do not affect match scores."
        onChange={(event) => {
          update.reset();
          setLevel(event.target.value as ExperienceLevel);
        }}
      >
        {Object.entries(EXPERIENCE_LEVELS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </SelectField>
      {update.error && <Alert tone="error">{update.error.message}</Alert>}
      {update.isSuccess && <Alert tone="success">Your details are saved.</Alert>}
      <Button type="submit" busy={update.isPending}>
        Save changes
      </Button>
    </form>
  );
}

const NO_PASSWORDS = { current_password: "", new_password: "", repeat: "" };

function PasswordForm() {
  const form = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState(NO_PASSWORDS);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const change = useChangePassword();

  const bind = (name: keyof typeof NO_PASSWORDS) => ({
    type: "password",
    value: values[name],
    onChange: (event: { target: { value: string } }) => {
      change.reset();
      setValues({ ...values, [name]: event.target.value });
    },
    error: errors[name],
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const { current_password, new_password, repeat } = values;
    const found = collectErrors({
      current_password: checkRequired(current_password, "Enter your current password."),
      new_password: checkNewPassword(new_password),
      repeat: repeat === new_password ? undefined : "The two passwords are different.",
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirstError(event.currentTarget);
    change.mutate({ current_password, new_password }, {
      onSuccess: () => setValues(NO_PASSWORDS),
      onError: (error) => {
        setErrors(toApiError(error).fieldErrors);
        if (form.current) focusFirstError(form.current);
      },
    });
  }

  return (
    <form ref={form} onSubmit={handleSubmit} noValidate className="space-y-4">
      <TextField label="Current password" autoComplete="current-password" {...bind("current_password")} />
      <TextField label="New password" autoComplete="new-password" hint="At least 8 characters." {...bind("new_password")} />
      <TextField label="Repeat the new password" autoComplete="new-password" {...bind("repeat")} />
      {change.error && <Alert tone="error">{change.error.message}</Alert>}
      {change.isSuccess && (
        <Alert tone="success">Your password is changed. You are logged out everywhere except here.</Alert>
      )}
      <Button type="submit" busy={change.isPending}>
        Change password
      </Button>
    </form>
  );
}

function DeleteAccount() {
  const [isConfirming, setIsConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<string>();
  const remove = useDeleteAccount();
  const { logOut } = useAuth();

  function handleDelete() {
    const missing = checkRequired(password, "Enter your password.");
    setProblem(missing);
    if (missing) return;
    remove.mutate(password, {
      onSuccess: logOut,
      onError: (error) => setProblem(toApiError(error).fieldErrors.password),
    });
  }

  function handleClose() {
    setIsConfirming(false);
    setPassword("");
    setProblem(undefined);
    remove.reset();
  }

  return (
    <>
      <p className="mb-4 text-ink-2">
        This erases your profile, resumes with their files, jobs, applications, match reports and interviews.
      </p>
      <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
        <Trash2 aria-hidden="true" />
        Delete account
      </Button>
      {isConfirming && (
        <ConfirmDialog
          title="Delete your account?" confirmLabel="Delete everything" busy={remove.isPending} error={remove.error}
          onClose={handleClose} onConfirm={handleDelete}
        >
          <p className="mb-4">
            Your account and everything in it will be <strong>erased permanently</strong>. This cannot be undone.
          </p>
          <TextField
            label="Your password" type="password" autoComplete="current-password" value={password} error={problem}
            onChange={(event) => setPassword(event.target.value)}
          />
        </ConfirmDialog>
      )}
    </>
  );
}
