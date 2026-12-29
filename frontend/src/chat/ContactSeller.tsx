import { Alert, Button, Stack, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "react-oidc-context";
import { useLocation, useNavigate } from "react-router";
import type { Article, Conversation } from "../api/types";
import { useAction } from "../api/useAction";
import { useApi } from "../api/useApi";
import { getRoles } from "../auth/roles";
import { MessageForm } from "./MessageForm";

/** State of the contact form; to be held by a component that stays mounted while the article reloads. */
export function useContactSeller(articleId: string) {
  const api = useApi();
  const navigate = useNavigate();
  const action = useAction();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  async function send(body: string) {
    const conversation = await action.run(() =>
      api.catalog<Conversation>("/conversations", { method: "POST", body: { article_id: articleId, body } }),
    );
    // A user who has left the page meanwhile is not pulled to the conversation.
    if (conversation && mounted.current) navigate(`/messages/${encodeURIComponent(conversation.id)}`);
  }

  return { open, setOpen, draft, setDraft, send, pending: action.pending, message: action.message };
}

export type ContactSellerState = ReturnType<typeof useContactSeller>;

/**
 * Article page: "contact the seller" for a buyer, an invitation to sign in for a visitor, nothing for the
 * owner of the article or an account without the buyer role (display only: the API checks the rights).
 */
export function ContactSeller({ article, contact }: { article: Article; contact: ContactSellerState }) {
  const auth = useAuth();
  const location = useLocation();
  if (article.status !== "PUBLISHED" || auth.isLoading) return null;

  if (!auth.user) {
    return (
      <Alert
        severity="info"
        action={
          <Button color="inherit" onClick={() => void auth.signinRedirect({ state: { returnTo: location.pathname } })}>
            Se connecter
          </Button>
        }
      >
        Connectez-vous avec un compte acheteur pour contacter le vendeur.
      </Alert>
    );
  }
  if (auth.user.profile.sub === article.seller_id || !getRoles(auth.user).includes("buyer")) return null;

  if (!contact.open) {
    return (
      <Button variant="contained" onClick={() => contact.setOpen(true)} sx={{ alignSelf: { xs: "stretch", sm: "flex-start" } }}>
        Contacter le vendeur
      </Button>
    );
  }
  return (
    <Stack component="section" aria-labelledby="contact-title" spacing={1.5} sx={{ maxWidth: 640 }}>
      <Typography variant="h5" component="h2" id="contact-title">
        Contacter le vendeur
      </Typography>
      <MessageForm
        label="Contacter le vendeur"
        draft={contact.draft}
        onDraftChange={contact.setDraft}
        onSend={(body) => void contact.send(body)}
        pending={contact.pending}
        error={contact.message}
        autoFocus
      />
    </Stack>
  );
}
