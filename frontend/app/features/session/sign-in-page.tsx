import { useSignIn } from "@/features/session/api";
import { formText } from "@/shared/form";

/** VeSync accounts are regional. The backend expects an ISO 3166-1 alpha-2 code in capitals. */
const COUNTRY_CODE_PATTERN = "[A-Za-z]{2}";

/** The browser's region is usually the account's country. */
function defaultCountryCode() {
  return new Intl.Locale(navigator.language).maximize().region ?? "";
}

export function SignInPage() {
  const signIn = useSignIn();

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-sm flex-col justify-center gap-6 p-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">Levoit</h1>
        <p className="text-base-content/70">
          Sign in with the VeSync account that your purifier is registered to.
        </p>
      </header>
      <form
        className="card space-y-4 bg-base-100 p-6 card-border"
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          signIn.mutate({
            email: formText(form, "email"),
            password: formText(form, "password"),
            countryCode: formText(form, "countryCode").toUpperCase(),
          });
        }}
      >
        <label className="floating-label">
          <span>Email</span>
          <input
            className="input w-full"
            name="email"
            type="email"
            autoComplete="username"
            placeholder="Email"
            required
          />
        </label>
        <label className="floating-label">
          <span>Password</span>
          <input
            className="input w-full"
            name="password"
            type="password"
            autoComplete="current-password"
            placeholder="Password"
            required
          />
        </label>
        <label className="floating-label">
          <span>Account country</span>
          <input
            className="input w-full uppercase"
            name="countryCode"
            defaultValue={defaultCountryCode()}
            placeholder="Account country, such as CZ"
            pattern={COUNTRY_CODE_PATTERN}
            title="Two-letter country code, such as CZ or US."
            maxLength={2}
            autoCapitalize="characters"
            required
          />
        </label>
        {signIn.isError && (
          <p role="alert" className="text-sm text-error">
            {signIn.error.message}
          </p>
        )}
        <button className="btn w-full btn-primary" type="submit" disabled={signIn.isPending}>
          {signIn.isPending && <span className="loading loading-sm loading-spinner" />}
          Sign in
        </button>
        <p className="text-xs text-base-content/60">
          The server saves only the session token, never your password.
        </p>
      </form>
    </main>
  );
}
