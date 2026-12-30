import { afterEach, describe, expect, it, vi } from "vitest";
import { askQuestion, syncDrive } from "./api";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("Nimbus API response handling", () => {
  it("rejects a sync response that omits required counters", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
      sync_id: "incomplete-sync",
      source: "gdrive",
      files_discovered: 2
    }), { status: 200, headers: { "Content-Type": "application/json" } })));

    await expect(syncDrive()).rejects.toThrow("Sync response does not match the Nimbus API contract.");
  });

  it("rejects malformed JSON instead of treating an invalid response as success", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("not-json", {
      status: 200,
      headers: { "Content-Type": "application/json" }
    })));
    await expect(askQuestion("What is the refund policy?")).rejects.toThrow(
      "The server returned an unreadable response."
    );
  });

  it("translates an aborted answer request into a visible timeout error", async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn((_input: RequestInfo | URL, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          reject(new DOMException("The operation was aborted.", "AbortError"));
        }, { once: true });
      }));
    vi.stubGlobal("fetch", fetchMock);

    const pending = askQuestion("What is the refund policy?");
    const assertion = expect(pending).rejects.toThrow("The request timed out. Check the backend and try again.");
    await vi.advanceTimersByTimeAsync(150_001);
    await assertion;
  });
});
