import { describe, expect, it, vi } from "vitest";
import type { ChatMessage } from "../api/types";
import { fetchNewMessages, mergeMessages, messageLength } from "./messages";

const message = (n: number): ChatMessage => ({
  id: `m${n}`,
  body: `text ${n}`,
  mine: false,
  created_at: new Date(Date.UTC(2026, 11, 29, 10, 0, n)).toISOString(),
});
/** Server side: `count` messages, answered newest first by pages of two. */
const server = (count: number) =>
  vi.fn(async (offset: number) => ({
    items: Array.from({ length: count }, (_, i) => message(count - i)).slice(offset, offset + 2),
    total: count,
  }));

describe("mergeMessages", () => {
  it("orders oldest first without duplicates", () => {
    expect(mergeMessages([message(2), message(1)], [message(3), message(2)]).map((m) => m.id)).toEqual(["m1", "m2", "m3"]);
  });
});

describe("fetchNewMessages", () => {
  it("reads only the first page when nothing is known yet", async () => {
    const getPage = server(5);
    expect((await fetchNewMessages(getPage, new Set())).items.map((m) => m.id)).toEqual(["m5", "m4"]);
    expect(getPage).toHaveBeenCalledTimes(1);
  });

  it("reads further pages until a known message, so that no message is skipped", async () => {
    const getPage = server(7);
    const { items, total } = await fetchNewMessages(getPage, new Set(["m2"]));
    expect(items.map((m) => m.id)).toEqual(["m7", "m6", "m5", "m4", "m3", "m2"]);
    expect(total).toBe(7);
    expect(getPage).toHaveBeenCalledTimes(3);
  });

  it("stops at the end of the list", async () => {
    const getPage = server(3);
    await fetchNewMessages(getPage, new Set(["elsewhere"]));
    expect(getPage).toHaveBeenCalledTimes(2);
  });
});

describe("messageLength", () => {
  it("counts the code points of the trimmed text", () => {
    expect(messageLength("  a😀  ")).toBe(2);
  });
});
