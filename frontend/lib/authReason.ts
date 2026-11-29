// RUN T7: why the server refused a request with 401, in one line for the
// person, and where to send them. The server names the reason in the
// `X-Auth-Reason` header (backend/app/core/auth.py). No imports, so
// `node --test` can run it.

export type AuthReason = "expired" | "invalid" | "user_inactive" | "signed_out";

const MESSAGES: Record<AuthReason, string> = {
  expired: "Your session expired. Sign in again.",
  invalid: "Your sign-in could not be checked. Sign in again.",
  user_inactive: "This account is disabled. Ask your administrator.",
  signed_out: "You were signed out (password changed or signed out everywhere). Sign in again.",
};

export function authReasonMessage(reason: string | null | undefined): string | null {
  return reason && reason in MESSAGES ? MESSAGES[reason as AuthReason] : null;
}

/** /login with the reason and the page to come back to (same rule as
 *  session-gate's loginUrl: never back to /login itself). */
export function reasonLoginUrl(reason: string, pathname: string, search: string): string {
  const params = new URLSearchParams();
  if (authReasonMessage(reason)) params.set("reason", reason);
  const here = (pathname || "/") + (search || "");
  if (pathname && pathname !== "/" && !pathname.startsWith("/login")) params.set("next", here);
  const q = params.toString();
  return q ? `/login?${q}` : "/login";
}
