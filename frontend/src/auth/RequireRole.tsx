import { Alert, CircularProgress, Stack } from "@mui/material";
import type { ReactNode } from "react";
import { useEffect } from "react";
import { useAuth } from "react-oidc-context";
import { useLocation } from "react-router";
import { getRoles, ROLE_LABELS, type Role } from "./roles";

/**
 * Route guard: signed out → redirect to the Keycloak sign-in (then back to the requested
 * page); signed in without the role → "access denied". Display guard only.
 */
export function RequireRole({ role, children }: { role: Role | Role[]; children: ReactNode }) {
  const auth = useAuth();
  const allowed = Array.isArray(role) ? role : [role];
  const location = useLocation();
  const returnTo = location.pathname + location.search;
  const mustSignIn = !auth.isLoading && !auth.isAuthenticated && !auth.error;

  useEffect(() => {
    if (mustSignIn) void auth.signinRedirect({ state: { returnTo } });
    // `auth` changes on every render; only `mustSignIn` and `returnTo` trigger the redirect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mustSignIn, returnTo]);

  if (auth.error) {
    return <Alert severity="error">La connexion a échoué : {auth.error.message}</Alert>;
  }
  if (auth.isLoading || !auth.isAuthenticated) {
    return (
      <Stack direction="row" spacing={2} role="status" sx={{ alignItems: "center" }}>
        <CircularProgress size={20} />
        <span>Redirection vers la connexion…</span>
      </Stack>
    );
  }
  const roles = getRoles(auth.user);
  if (!allowed.some((r) => roles.includes(r))) {
    return (
      <Alert severity="warning">
        Accès refusé : cette page est réservée aux utilisateurs ayant le rôle {allowed.map((r) => `« ${ROLE_LABELS[r]} »`).join(" ou ")}.
      </Alert>
    );
  }
  return <>{children}</>;
}
