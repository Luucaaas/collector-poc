import { act, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Conversation } from "../api/types";
import { CONVERSATIONS_POLL_MS } from "../chat/messages";
import { json, problem, renderWithConfig, stubApi } from "../test/api";
import { MessagesPage } from "./MessagesPage";

vi.mock("react-oidc-context", () => ({ useAuth: () => ({ user: { access_token: "t", profile: { sub: "u1" } } }) }));

const conversation = (id: string, over: Partial<Conversation> = {}): Conversation => ({
  id,
  article_id: "a1",
  article_title: "Boba Fett",
  shop_name: "La malle d'Alice",
  my_role: "SELLER",
  last_message: { id: `${id}-1`, body: "Bonjour", mine: false, created_at: "2026-12-29T10:00:00Z" },
  created_at: "2026-12-29T10:00:00Z",
  ...over,
});
const list = (items: Conversation[]) => json({ items, total: items.length });

const renderPage = () =>
  renderWithConfig(
    <MemoryRouter>
      <MessagesPage />
    </MemoryRouter>,
  );
const advance = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
const cards = () => within(screen.getByRole("list", { name: "Conversations" })).getAllByRole("listitem");

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("MessagesPage", () => {
  it("distinguishes purchases from sales, and two buyers of the same article without any identity", async () => {
    const calls = stubApi(() =>
      list([
        conversation("k1"),
        conversation("k2", { created_at: "2026-12-28T09:00:00Z" }),
        conversation("k3", { my_role: "BUYER", shop_name: "Rétro Bob", article_title: "Game Boy" }),
      ]),
    );
    renderPage();
    await advance();
    expect(calls[0].path).toBe("/conversations/me?limit=20&offset=0");
    const [first, second, third] = cards();
    expect(first).toHaveTextContent("Vente");
    expect(first).toHaveTextContent("Acheteur · conversation ouverte le 29/12/2026");
    expect(second).toHaveTextContent("Acheteur · conversation ouverte le 28/12/2026");
    expect(third).toHaveTextContent("Achat");
    expect(third).toHaveTextContent("Rétro Bob : Bonjour");
    expect(within(third).getByRole("link")).toHaveAttribute("href", "/messages/k3");
  });

  it("updates every 10 seconds and announces only a new received message", async () => {
    let items = [conversation("k1")];
    const calls = stubApi(() => list(items));
    renderPage();
    await advance();
    await advance(CONVERSATIONS_POLL_MS - 1);
    expect(calls).toHaveLength(1);
    expect(screen.queryByText(/Nouveau message/)).not.toBeInTheDocument();

    items = [conversation("k1", { last_message: { id: "k1-2", body: "Toujours disponible ?", mine: false, created_at: "2026-12-29T11:00:00Z" } })];
    await advance(1);
    expect(calls).toHaveLength(2);
    expect(cards()[0]).toHaveTextContent("Toujours disponible ?");
    expect(screen.getByText("Nouveau message à propos de « Boba Fett »")).toHaveAttribute("aria-live", "polite");
  });

  it("stops while the tab is hidden and once unmounted", async () => {
    const calls = stubApi(() => list([]));
    const view = renderPage();
    await advance();
    expect(screen.getByText("Aucune conversation")).toBeInTheDocument();
    const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    await advance(CONVERSATIONS_POLL_MS * 3);
    expect(calls).toHaveLength(1);
    visibility.mockReturnValue("visible");
    await act(async () => void document.dispatchEvent(new Event("visibilitychange")));
    expect(calls).toHaveLength(2);
    view.unmount();
    await advance(CONVERSATIONS_POLL_MS * 3);
    expect(calls).toHaveLength(2);
    visibility.mockRestore();
  });

  it("keeps the list and shows the error when an update fails", async () => {
    let fail = false;
    stubApi(() => (fail ? problem(500) : list([conversation("k1")])));
    renderPage();
    await advance();
    fail = true;
    await advance(CONVERSATIONS_POLL_MS);
    expect(screen.getByText("Le serveur a rencontré une erreur. Réessayez plus tard.")).toBeInTheDocument();
    expect(cards()).toHaveLength(1);
  });
});
