import { act, fireEvent, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatMessage, Conversation } from "../api/types";
import { THREAD_POLL_MS } from "../chat/messages";
import { ConfigContext } from "../config";
import { CONFIG, json, problem, renderWithConfig, stubApi, type Call } from "../test/api";
import { ConversationPage } from "./ConversationPage";

let user: { access_token: string; profile: { sub: string } };
vi.mock("react-oidc-context", () => ({ useAuth: () => ({ user }) }));

const at = (n: number) => new Date(Date.UTC(2026, 11, 29, 10, 0, n)).toISOString();
const message = (n: number, mine = false, body = `message ${n}`): ChatMessage => ({ id: `m${n}`, body, mine, created_at: at(n) });
const conversation = (over: Partial<Conversation> = {}): Conversation => ({
  id: "k1",
  article_id: "a1",
  article_title: "Boba Fett",
  shop_name: "La malle d'Alice",
  my_role: "BUYER",
  last_message: message(1),
  created_at: at(0),
  ...over,
});

/** Simulated API: `store` holds the messages, oldest first; `post` overrides the answer to a send. */
function serve(store: ChatMessage[], details = conversation(), post?: () => Response) {
  return stubApi((call: Call) => {
    if (call.method === "POST") {
      if (post) return post();
      const sent = message(store.length + 1, true, (call.body as { body: string }).body);
      store.push(sent);
      return json(sent, 201);
    }
    const url = new URL(call.path, "https://x");
    if (url.pathname.endsWith("/messages")) {
      const offset = Number(url.searchParams.get("offset"));
      const limit = Number(url.searchParams.get("limit"));
      return json({ items: [...store].reverse().slice(offset, offset + limit), total: store.length });
    }
    return json(details);
  });
}

const tree = (id = "k1") => (
  <MemoryRouter initialEntries={[`/messages/${id}`]}>
    <Routes>
      <Route path="/messages/:conversationId" element={<ConversationPage />} />
    </Routes>
  </MemoryRouter>
);
const advance = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
const shown = () => within(screen.getByRole("region", { name: "Fil de la conversation" })).queryAllByRole("listitem");
const bodies = () => shown().map((li) => li.querySelectorAll("p")[1].textContent);
const input = () => screen.getByRole("textbox", { name: "Votre message" });
const type = (value: string) => fireEvent.change(input(), { target: { value } });
const send = () => fireEvent.click(screen.getByRole("button", { name: "Envoyer" }));

beforeEach(() => {
  vi.useFakeTimers();
  user = { access_token: "t", profile: { sub: "u1" } };
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("ConversationPage", () => {
  it("shows the thread oldest first, with the shop name for a buyer and bodies as plain text", async () => {
    serve([message(1, true, '<img src=x onerror="alert(1)">'), message(2)]);
    renderWithConfig(tree());
    await advance();
    expect(screen.getByRole("heading", { level: 1, name: "Boba Fett" })).toBeInTheDocument();
    expect(screen.getByText("Vous achetez · conversation avec La malle d'Alice")).toBeInTheDocument();
    expect(bodies()).toEqual(['<img src=x onerror="alert(1)">', "message 2"]);
    expect(document.querySelector("img")).toBeNull();
    expect(shown()[0]).toHaveTextContent("Vous ·");
    expect(shown()[1]).toHaveTextContent("La malle d'Alice ·");
    expect(screen.getByRole("link", { name: "Voir l'article" })).toHaveAttribute("href", "/catalogue/a1");
  });

  it("names the other party \"Acheteur\" for the seller", async () => {
    serve([message(1)], conversation({ my_role: "SELLER" }));
    renderWithConfig(tree());
    await advance();
    expect(shown()[0]).toHaveTextContent("Acheteur ·");
    expect(screen.getByText(/Vous vendez .* conversation avec un acheteur, ouverte le 29\/12\/2026/)).toBeInTheDocument();
  });

  it("updates every 5 seconds without duplicates, keeps the draft and announces the new message", async () => {
    const store = [message(1)];
    serve(store);
    renderWithConfig(tree());
    await advance();
    type("brouillon en cours");
    store.push(message(2, false, "Oui, elle est complète."));
    await advance(THREAD_POLL_MS);
    expect(bodies()).toEqual(["message 1", "Oui, elle est complète."]);
    expect(input()).toHaveValue("brouillon en cours");
    expect(screen.getByText("Nouveau message de La malle d'Alice : Oui, elle est complète.")).toHaveAttribute("aria-live", "polite");
    await advance(THREAD_POLL_MS);
    expect(shown()).toHaveLength(2);
  });

  it("loads older messages and keeps every message when many arrive between two updates", async () => {
    const store = Array.from({ length: 25 }, (_, i) => message(i + 1));
    serve(store);
    renderWithConfig(tree());
    await advance();
    expect(shown()).toHaveLength(20);
    expect(bodies()[0]).toBe("message 6");

    fireEvent.click(screen.getByRole("button", { name: "Afficher les messages précédents" }));
    await advance();
    expect(shown()).toHaveLength(25);
    expect(screen.queryByRole("button", { name: "Afficher les messages précédents" })).not.toBeInTheDocument();

    for (let n = 26; n <= 70; n++) store.push(message(n));
    await advance(THREAD_POLL_MS);
    expect(bodies()).toEqual(store.map((m) => m.body));
    expect(screen.getByText("45 nouveaux messages de La malle d'Alice")).toBeInTheDocument();
  });

  it("sends the trimmed text once, shows it at once and clears the draft", async () => {
    const calls = serve([message(1)]);
    renderWithConfig(tree());
    await advance();
    type("  Merci !  ");
    send();
    await advance();
    expect(calls.filter((c) => c.method === "POST")).toEqual([{ method: "POST", path: "/conversations/k1/messages", body: { body: "Merci !" } }]);
    expect(bodies()).toEqual(["message 1", "Merci !"]);
    expect(input()).toHaveValue("");
    await advance(THREAD_POLL_MS);
    expect(shown()).toHaveLength(2);
  });

  it("warns about contact details but lets the server decide, and keeps the draft when refused", async () => {
    const calls = serve([message(1)], conversation(), () =>
      problem(422, { errors: [{ field: "body", code: "CONTACT_PHONE" }] }),
    );
    renderWithConfig(tree());
    await advance();
    type("Appelez-moi au 06 12 34 56 78");
    expect(screen.getByText("Ce message serait refusé")).toBeInTheDocument();
    send();
    await advance();
    expect(calls.some((c) => c.method === "POST")).toBe(true);
    expect(screen.getByText("Le texte ne doit contenir aucun numéro de téléphone.")).toBeInTheDocument();
    expect(input()).toHaveValue("Appelez-moi au 06 12 34 56 78");
    expect(shown()).toHaveLength(1);
  });

  it.each([
    ["CONTACT_EMAIL", "Le texte ne doit contenir aucune adresse email."],
    ["STRING_TOO_SHORT", "Les données saisies sont invalides : message (texte trop court)."],
    ["STRING_TOO_LONG", "Les données saisies sont invalides : message (texte trop long)."],
  ])("translates the refusal %s", async (code, text) => {
    serve([message(1)], conversation(), () => problem(422, { errors: [{ field: "body", code }] }));
    renderWithConfig(tree());
    await advance();
    type("Bonjour");
    send();
    await advance();
    expect(screen.getByText(text)).toBeInTheDocument();
    expect(input()).toHaveValue("Bonjour");
  });

  it("does not send an empty or too long message", async () => {
    const calls = serve([message(1)]);
    renderWithConfig(tree());
    await advance();
    type("   ");
    send();
    expect(screen.getByText("Écrivez un message avant de l'envoyer.")).toBeInTheDocument();
    type("a".repeat(1001));
    send();
    await advance();
    expect(screen.getByText(/1001\/1000 caractères/)).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it.each([404, 422])("says that the conversation is unavailable on a %i and stops polling", async (status) => {
    const calls = stubApi(() => problem(status));
    renderWithConfig(tree());
    await advance();
    expect(screen.getByRole("heading", { level: 1, name: "Conversation indisponible" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Cette conversation n'existe pas, ou vous n'y participez pas.");
    await advance(THREAD_POLL_MS * 3);
    expect(calls).toHaveLength(1);
  });

  it("never shows the messages or the draft of the previous user", async () => {
    serve([message(1, false, "secret of u1")]);
    const view = renderWithConfig(tree());
    await advance();
    type("draft of u1");

    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    user = { access_token: "t2", profile: { sub: "u2" } };
    view.rerender(<ConfigContext.Provider value={CONFIG}>{tree()}</ConfigContext.Provider>);
    await advance();
    expect(screen.queryByText("secret of u1")).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("draft of u1")).not.toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Chargement de la conversation" })).toBeInTheDocument();
  });

  it("keeps the thread and the draft when the access token is renewed", async () => {
    serve([message(1)]);
    const view = renderWithConfig(tree());
    await advance();
    type("brouillon");
    user = { access_token: "renewed", profile: { sub: "u1" } };
    view.rerender(<ConfigContext.Provider value={CONFIG}>{tree()}</ConfigContext.Provider>);
    await advance();
    expect(input()).toHaveValue("brouillon");
    expect(shown()).toHaveLength(1);
  });
});
