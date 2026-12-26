import { afterEach, describe, expect, it, vi } from "vitest";
import { login, uploadCase } from "../api";

describe("upload API errors", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  describe("login API errors", () => {
    afterEach(() => {
      vi.unstubAllGlobals();
    });

    it("shows backend auth-mode errors instead of reporting a wrong password", async () => {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
        JSON.stringify({ detail: "Use the configured organization sign-in." }),
        { status: 404, headers: { "Content-Type": "application/json" } },
      )));

      await expect(login("admin", "admin1234"))
        .rejects.toThrow("Use the configured organization sign-in.");
    });

    it("reports invalid credentials for an authentication rejection", async () => {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
        JSON.stringify({ detail: "Invalid username or password" }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      )));

      await expect(login("admin", "wrong"))
        .rejects.toThrow("Invalid username or password");
    });

    it("explains how to recover from an empty proxy server error", async () => {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
        "",
        { status: 500, headers: { "Content-Type": "text/plain" } },
      )));

      await expect(login("user", "demo1234"))
        .rejects.toThrow("The API may be offline; start the backend at http://127.0.0.1:8000");
    });

    it("does not mistake a server error while checking the session for a signed-out user", async () => {
      const { getSession } = await import("../api");
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
        "",
        { status: 500, headers: { "Content-Type": "text/plain" } },
      )));

      await expect(getSession())
        .rejects.toThrow("The API may be offline; start the backend at http://127.0.0.1:8000");
    });
  });

  it("shows the backend's safe provider guidance instead of raw JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({
        detail: "Patram extraction failed; no decision was created. Patram endpoint returned HTTP 404. Check its route.",
      }),
      { status: 502, headers: { "Content-Type": "application/json" } },
    )));

    await expect(uploadCase(new File(["synthetic"], "claim.pdf", { type: "application/pdf" })))
      .rejects.toThrow("Patram endpoint returned HTTP 404. Check its route.");
  });

  it("uses an HTTP status fallback if the server response is not JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      "upstream unavailable",
      { status: 502, headers: { "Content-Type": "text/plain" } },
    )));

    await expect(uploadCase(new File(["synthetic"], "claim.pdf", { type: "application/pdf" })))
      .rejects.toThrow("upstream unavailable");
  });

  it("uses the generalized document upload endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({}),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ));
    vi.stubGlobal("fetch", fetchMock);

    await uploadCase(new File(["synthetic"], "scan.tiff", { type: "image/tiff" }));

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/documents/upload",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
