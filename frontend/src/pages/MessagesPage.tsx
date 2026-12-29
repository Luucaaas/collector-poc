import { Alert, Button, Card, CardActionArea, CardContent, Chip, Pagination, Stack, Typography } from "@mui/material";
import { useCallback, useRef, useState } from "react";
import { useAuth } from "react-oidc-context";
import { Link } from "react-router";
import type { Conversation, Page } from "../api/types";
import { useApi } from "../api/useApi";
import { usePolling } from "../api/usePolling";
import { CONVERSATIONS_POLL_MS, otherParty } from "../chat/messages";
import { Announcer } from "../components/Announcer";
import { EmptyState } from "../components/EmptyState";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { formatDateTime } from "../format";

export const CONVERSATIONS_PAGE_SIZE = 20;

function ConversationCard({ conversation }: { conversation: Conversation }) {
  const { last_message: last, my_role: role } = conversation;
  return (
    <Card component="li">
      <CardActionArea component={Link} to={`/messages/${encodeURIComponent(conversation.id)}`}>
        <CardContent>
          <Stack direction="row" spacing={1} sx={{ justifyContent: "space-between", alignItems: "flex-start" }}>
            <Typography variant="h6" component="h2" sx={{ overflowWrap: "anywhere" }}>
              {conversation.article_title}
            </Typography>
            <Chip size="small" color={role === "BUYER" ? "primary" : "secondary"} label={role === "BUYER" ? "Achat" : "Vente"} />
          </Stack>
          <Typography variant="body2" color="text.secondary">
            {role === "BUYER"
              ? conversation.shop_name
              : `Acheteur · conversation ouverte le ${formatDateTime(conversation.created_at)}`}
          </Typography>
          <Typography noWrap sx={{ mt: 1 }}>
            {last.mine ? "Vous" : otherParty(conversation)} : {last.body}
          </Typography>
          <Typography variant="caption" color="text.secondary" component="p">
            {formatDateTime(last.created_at)}
          </Typography>
        </CardContent>
      </CardActionArea>
    </Card>
  );
}

function Conversations() {
  const api = useApi();
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{ page: number; data: Page<Conversation> } | null>(null);
  const [announcement, setAnnouncement] = useState("");
  /** Last message seen per conversation, to announce only what arrives while the page is open. */
  const seen = useRef<{ page: number; messages: Map<string, string> } | null>(null);

  const update = useCallback(
    async (signal: AbortSignal) => {
      const offset = (page - 1) * CONVERSATIONS_PAGE_SIZE;
      const data = await api.catalog<Page<Conversation>>(`/conversations/me?limit=${CONVERSATIONS_PAGE_SIZE}&offset=${offset}`, {
        signal,
      });
      if (signal.aborted) return;
      const before = seen.current;
      // Page 1 holds the most recently active conversations: a new or changed one there has just received a message.
      if (before?.page === 1 && page === 1) {
        const received = data.items.filter((c) => !c.last_message.mine && before.messages.get(c.id) !== c.last_message.id);
        if (received.length > 0) {
          setAnnouncement(`Nouveau message à propos de ${received.map((c) => `« ${c.article_title} »`).join(", ")}`);
        }
      }
      seen.current = { page, messages: new Map(data.items.map((c) => [c.id, c.last_message.id])) };
      setResult({ page, data });
    },
    [api, page],
  );
  const polling = usePolling(update, CONVERSATIONS_POLL_MS);
  const data = result?.page === page ? result.data : null;
  const pages = result ? Math.ceil(result.data.total / CONVERSATIONS_PAGE_SIZE) : 0;

  return (
    <Stack spacing={3} sx={{ maxWidth: 760, mx: "auto" }}>
      <PageHeader title="Messages" subtitle="Vos échanges avec les vendeurs et les acheteurs." />
      {polling.message && <Alert severity="error">{polling.message}</Alert>}
      {!data && !polling.message && <LoadingSkeleton label="Chargement des conversations" />}
      {data && data.items.length === 0 && (
        <EmptyState
          title="Aucune conversation"
          description="Pour écrire à un vendeur, ouvrez un article du catalogue."
          action={
            <Button component={Link} to="/catalogue" variant="contained">
              Voir le catalogue
            </Button>
          }
        />
      )}
      {data && data.items.length > 0 && (
        <Stack component="ul" spacing={1.5} aria-label="Conversations" sx={{ listStyle: "none", m: 0, p: 0 }}>
          {data.items.map((c) => (
            <ConversationCard key={c.id} conversation={c} />
          ))}
        </Stack>
      )}
      {pages > 1 && <Pagination count={pages} page={page} onChange={(_e, value) => setPage(value)} sx={{ alignSelf: "center" }} />}
      <Announcer>{announcement}</Announcer>
    </Stack>
  );
}

/** Conversations of the signed-in user (`/messages`), as a buyer and as a seller. */
export function MessagesPage() {
  const auth = useAuth();
  // Keyed by user: one never sees the conversations of another.
  return <Conversations key={auth.user?.profile.sub} />;
}
