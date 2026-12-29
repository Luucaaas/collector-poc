import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatMessage } from "../api/types";
import { MessageThread } from "./MessageThread";

const message = (n: number, mine = false): ChatMessage => ({ id: `m${n}`, body: `text ${n}`, mine, created_at: "2026-12-29T10:00:00Z" });
const ITEM = 100;

// jsdom has no layout: each message is 100 px high in a box of 200 px.
beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockImplementation(function (this: HTMLElement) {
    return this.querySelectorAll("li").length * ITEM;
  });
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(200);
});
afterEach(() => vi.restoreAllMocks());

function mount(messages: ChatMessage[]) {
  const view = render(<MessageThread messages={messages} otherName="Acheteur" />);
  const box = screen.getByRole("region", { name: "Fil de la conversation" });
  return {
    box,
    update: (next: ChatMessage[]) => view.rerender(<MessageThread messages={next} otherName="Acheteur" />),
    readAt: (top: number) => {
      box.scrollTop = top;
      fireEvent.scroll(box);
    },
  };
}
const three = [message(3), message(4), message(5)];

describe("MessageThread: reading position", () => {
  it("opens at the bottom and follows new messages there", () => {
    const thread = mount(three);
    expect(thread.box.scrollTop).toBe(300);
    thread.readAt(100);
    thread.update([...three, message(6)]);
    expect(thread.box.scrollTop).toBe(400);
  });

  it("does not move a reader who is higher up, unless the new message is their own", () => {
    const thread = mount(three);
    thread.readAt(20);
    thread.update([...three, message(6)]);
    expect(thread.box.scrollTop).toBe(20);
    thread.update([...three, message(6), message(7, true)]);
    expect(thread.box.scrollTop).toBe(500);
  });

  it("keeps the same message in view when older ones are added above", () => {
    const thread = mount(three);
    thread.readAt(20);
    thread.update([message(1), message(2), ...three]);
    expect(thread.box.scrollTop).toBe(220);
  });
});
