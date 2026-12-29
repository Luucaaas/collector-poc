import type { ChatMessage, Conversation, Page } from "../api/types";

export const MESSAGES_PAGE_SIZE = 20;
export const MESSAGE_MAX = 1000;
export const THREAD_POLL_MS = 5_000;
export const CONVERSATIONS_POLL_MS = 10_000;

/** Length as the server counts it: code points of the trimmed text. */
export const messageLength = (body: string): number => Array.from(body.trim()).length;

/** Union of two sets of messages by identifier, oldest first (the API answers newest first). */
export function mergeMessages(current: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const byId = new Map(current.map((m) => [m.id, m]));
  for (const message of incoming) byId.set(message.id, message);
  return [...byId.values()].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at) || a.id.localeCompare(b.id));
}

/**
 * Most recent messages, down to the first one already known. More than a page may have arrived since the
 * last update (hidden tab, network failure): the following pages are then read, so that no message is
 * missing in the middle of the thread. With nothing known yet, only the first page is read.
 */
export async function fetchNewMessages(
  getPage: (offset: number) => Promise<Page<ChatMessage>>,
  known: ReadonlySet<string>,
): Promise<Page<ChatMessage>> {
  const items: ChatMessage[] = [];
  let offset = 0;
  for (;;) {
    const page = await getPage(offset);
    items.push(...page.items);
    offset += page.items.length;
    if (known.size === 0 || page.items.length === 0 || offset >= page.total || page.items.some((m) => known.has(m.id))) {
      return { items, total: page.total };
    }
  }
}

/** The other participant, without any identity: the shop name, or "Acheteur". */
export const otherParty = (conversation: Conversation): string =>
  conversation.my_role === "BUYER" ? conversation.shop_name : "Acheteur";
