import { Alert, Button, Stack } from "@mui/material";
import { useCallback, useRef, useState } from "react";
import { useAuth } from "react-oidc-context";
import { Link, useParams } from "react-router";
import type { ChatMessage, Conversation, Page } from "../api/types";
import { useAction } from "../api/useAction";
import { useApi } from "../api/useApi";
import { usePolling } from "../api/usePolling";
import { MessageForm } from "../chat/MessageForm";
import { MessageThread } from "../chat/MessageThread";
import { fetchNewMessages, mergeMessages, MESSAGES_PAGE_SIZE, otherParty, THREAD_POLL_MS } from "../chat/messages";
import { Announcer } from "../components/Announcer";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { formatDateTime } from "../format";

const BackLink = () => (
  <Button component={Link} to="/messages" sx={{ alignSelf: "flex-start" }}>
    ← Retour aux messages
  </Button>
);

interface Thread {
  /** Messages read from the list endpoint: a gapless run ending with the most recent ones. */
  listed: ChatMessage[];
  /** Messages just sent, shown before the next update lists them. */
  sent: ChatMessage[];
  total: number;
}

function ConversationView({ conversationId }: { conversationId: string }) {
  const api = useApi();
  const path = `/conversations/${encodeURIComponent(conversationId)}`;
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [thread, setThread] = useState<Thread | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [draft, setDraft] = useState("");
  const sending = useAction();
  const older = useAction();
  // Read by the periodic update without restarting it.
  const loaded = useRef<{ conversation: Conversation | null; ids: Set<string>; first: boolean }>({
    conversation: null,
    ids: new Set(),
    first: true,
  });

  const getPage = useCallback(
    (offset: number, signal?: AbortSignal) =>
      api.catalog<Page<ChatMessage>>(`${path}/messages?limit=${MESSAGES_PAGE_SIZE}&offset=${offset}`, { signal }),
    [api, path],
  );

  const update = useCallback(
    async (signal: AbortSignal) => {
      const known = loaded.current;
      const details = known.conversation ?? (await api.catalog<Conversation>(path, { signal }));
      const page = await fetchNewMessages((offset) => getPage(offset, signal), known.ids);
      if (signal.aborted) return;
      known.conversation = details;
      const received = known.first ? [] : page.items.filter((m) => !m.mine && !known.ids.has(m.id));
      known.first = false;
      for (const message of page.items) known.ids.add(message.id);
      setConversation(details);
      setThread((t) => ({ listed: mergeMessages(t?.listed ?? [], page.items), sent: t?.sent ?? [], total: page.total }));
      if (received.length === 1) setAnnouncement(`Nouveau message de ${otherParty(details)} : ${received[0].body}`);
      else if (received.length > 1) setAnnouncement(`${received.length} nouveaux messages de ${otherParty(details)}`);
    },
    [api, path, getPage],
  );
  const polling = usePolling(update, THREAD_POLL_MS);

  async function send(body: string) {
    const message = await sending.run(() => api.catalog<ChatMessage>(`${path}/messages`, { method: "POST", body: { body } }));
    if (!message) return;
    setDraft("");
    setThread((t) => t && { ...t, sent: [...t.sent, message] });
  }

  async function loadOlder() {
    if (!thread) return;
    // Messages arrived meanwhile only shift the pages towards known ones: duplicates, never a hole.
    const page = await older.run(() => getPage(thread.listed.length));
    if (!page) return;
    for (const message of page.items) loaded.current.ids.add(message.id);
    setThread((t) => t && { ...t, listed: mergeMessages(t.listed, page.items), total: page.total });
  }

  if (polling.notFound || !conversation || !thread) {
    return (
      <Stack spacing={3}>
        <BackLink />
        {polling.message ? (
          <>
            <PageHeader title="Conversation indisponible" />
            <Alert severity="error">
              {polling.notFound ? "Cette conversation n'existe pas, ou vous n'y participez pas." : polling.message}
            </Alert>
          </>
        ) : (
          <LoadingSkeleton label="Chargement de la conversation" />
        )}
      </Stack>
    );
  }

  const messages = mergeMessages(thread.listed, thread.sent);
  return (
    <Stack spacing={2} sx={{ maxWidth: 760, mx: "auto" }}>
      <BackLink />
      <PageHeader
        title={conversation.article_title}
        subtitle={
          conversation.my_role === "BUYER"
            ? `Vous achetez · conversation avec ${conversation.shop_name}`
            : `Vous vendez (${conversation.shop_name}) · conversation avec un acheteur, ouverte le ${formatDateTime(conversation.created_at)}`
        }
      />
      <Button component={Link} to={`/catalogue/${encodeURIComponent(conversation.article_id)}`} sx={{ alignSelf: "flex-start" }}>
        Voir l'article
      </Button>
      {polling.message && <Alert severity="warning">Mise à jour impossible. {polling.message}</Alert>}
      {older.message && <Alert severity="error">{older.message}</Alert>}
      {thread.total > thread.listed.length && (
        <Button variant="outlined" onClick={() => void loadOlder()} disabled={older.pending} sx={{ alignSelf: "center" }}>
          {older.pending ? "Chargement…" : "Afficher les messages précédents"}
        </Button>
      )}
      <MessageThread messages={messages} otherName={otherParty(conversation)} />
      <Announcer>{announcement}</Announcer>
      <MessageForm
        label="Répondre"
        draft={draft}
        onDraftChange={setDraft}
        onSend={(body) => void send(body)}
        pending={sending.pending}
        error={sending.message}
      />
    </Stack>
  );
}

/** One conversation (`/messages/:conversationId`), for its buyer and its seller. */
export function ConversationPage() {
  const { conversationId = "" } = useParams();
  const auth = useAuth();
  // Keyed by user and conversation: nothing (messages, draft) is carried from one to another.
  return <ConversationView key={`${auth.user?.profile.sub}:${conversationId}`} conversationId={conversationId} />;
}
