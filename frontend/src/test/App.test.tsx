import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "../App";
import type { Case, DecisionStatus } from "../types";

const acceptedCase: Case = vi.hoisted(() => ({
  id: "synthetic-clean-001",
  owner_id: "user",
  status: "ACCEPT",
  possible_duplicate_upload: false,
  risk_level: "low",
  fields: {
    claimant_name: {
      value: "Anita Sharma", page_number: 1, confidence: 0.97,
      source_bbox: [20, 20, 220, 55], pass1_match: true,
      pass2_match: true, decision_status: "ACCEPT",
    },
  },
  rules: [
    { rule_id: "R-001", passed: true, status: "ACCEPT", explanation: "Required bundle is complete." },
  ],
  pass1: { claimant_name: "Anita Sharma", deceased_name: "Rajesh Sharma",
    ppo_number: "PPO123456", pension_amount: "25000", account_number: "123456789012",
    ifsc: "SBIN0001234", death_date: "2025-01-20", raw_ocr: "Synthetic claim" },
  pass2: { claimant_name: "Anita Sharma", deceased_name: "Rajesh Sharma",
    ppo_number: "PPO123456", pension_amount: "25000", account_number: "123456789012",
    ifsc: "SBIN0001234", death_date: "2025-01-20", raw_ocr: "Synthetic claim" },
  documents: ["claim_form", "death_certificate", "ppo", "identity", "bank"],
  blur_variance: 165,
  skew_angle: 1,
  prompt_injection: false,
  model_version: "demo-extractor-v1",
  prompt_version: "dual-pass-v1",
  rule_version: "rules-v1",
  created_at: "2025-06-10T10:00:00Z",
  audit: [],
}));

vi.mock("../api", () => ({
  getSession: vi.fn().mockResolvedValue({ username: "admin", role: "admin", name: "Reviewer Admin" }),
  login: vi.fn().mockResolvedValue({ username: "admin", role: "admin", name: "Reviewer Admin" }),
  logout: vi.fn().mockResolvedValue(undefined),
  askAssistant: vi.fn().mockResolvedValue({
    answer: "R-002 failed the image quality threshold.",
    model: "qwen2.5:3b",
    provider: "ollama",
  }),
  listCases: vi.fn().mockImplementation(async () => [acceptedCase]),
  evaluateDemo: vi.fn().mockResolvedValue(acceptedCase),
  uploadCase: vi.fn().mockResolvedValue(acceptedCase),
  reviewCase: vi.fn().mockImplementation(async (
    _id: string, reviewerId: string, reason: string, newValue: DecisionStatus,
  ) => {
    acceptedCase.status = newValue;
    acceptedCase.audit = [{
      reviewer_id: reviewerId,
      reason,
      new_value: newValue,
    }];
    return acceptedCase;
  }),
}));

describe("BharatDoc reviewer dashboard", () => {
  it("loads the queue and displays an explicit ACCEPT status", async () => {
    render(<App />);
    expect(await screen.findByText("Case review queue")).toBeInTheDocument();
    expect(await screen.findAllByText("ACCEPT")).not.toHaveLength(0);
  });

  it("loads a demo scenario and shows extracted evidence", async () => {
    render(<App />);
    expect(await screen.findByText("Synthetic scenario lab")).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Clean" }));
    expect(await screen.findByText("synthetic-clean-001")).toBeInTheDocument();
    expect(screen.getByText("Extracted fields")).toBeInTheDocument();
    expect(screen.getByText(/R-001/)).toBeInTheDocument();
  });

  it("accepts a case without an audit note and records an automatic reason", async () => {
    render(<App />);
    await screen.findByText("synthetic-clean-001");
    fireEvent.click(screen.getByText("synthetic-clean-001"));
    fireEvent.click(screen.getByRole("button", { name: "Accept" }));
    await waitFor(() => expect(screen.getByText("1 audit entry recorded")).toBeInTheDocument());
    const { reviewCase } = await import("../api");
    expect(reviewCase).toHaveBeenCalledWith(
      "synthetic-clean-001",
      "admin",
      "Reviewer recorded ACCEPT after reviewing the case evidence.",
      "ACCEPT",
      "DECISION",
    );
  });

  it("submits an Accept decision with a reviewer note", async () => {
    render(<App />);
    await screen.findByText("synthetic-clean-001");
    fireEvent.click(screen.getByText("synthetic-clean-001"));
    fireEvent.change(screen.getByPlaceholderText("Optional audit note (a reason is added automatically)"), {
      target: { value: "Synthetic data verified" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Accept" }));
    await waitFor(() => expect(screen.getByText("1 audit entry recorded")).toBeInTheDocument());
    expect(screen.getAllByText("ACCEPT").length).toBeGreaterThan(0);
  });

  it("uses the local reviewer assistant for a case question", async () => {
    render(<App />);
    await screen.findByText("synthetic-clean-001");
    fireEvent.click(screen.getByText("synthetic-clean-001"));
    fireEvent.change(screen.getByPlaceholderText("Ask about failed rules or evidence..."), {
      target: { value: "Which rules need review?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask assistant" }));
    expect(await screen.findByText("R-002 failed the image quality threshold.")).toBeInTheDocument();
  });

  it("opens the admin reliability page from workspace navigation", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "RE Reliability" }));
    expect(await screen.findByText("Evidence before scores")).toBeInTheDocument();
  });

  it("shows a claimant-specific page instead of the reviewer workspace", async () => {
    const { getSession } = await import("../api");
    vi.mocked(getSession).mockResolvedValueOnce({
      username: "user", role: "user", name: "Clerk User",
    });
    render(<App />);
    expect(await screen.findByText("Welcome, Clerk User")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "MC My claims" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "RE Reliability" })).not.toBeInTheDocument();
  });

  it("allows uploading a TIFF image from the claimant dashboard", async () => {
    const { getSession, listCases, uploadCase } = await import("../api");
    vi.mocked(getSession).mockResolvedValueOnce({
      username: "user", role: "user", name: "Clerk User",
    });
    vi.mocked(listCases).mockResolvedValueOnce([]);
    vi.mocked(uploadCase).mockResolvedValueOnce(acceptedCase);
    const { container } = render(<App />);
    await screen.findByText("Welcome, Clerk User");

    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (!input) throw new Error("Document upload input was not rendered.");
    const file = new File(["synthetic"], "scan.tiff", { type: "image/tiff" });
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => expect(uploadCase).toHaveBeenCalledWith(file));
  });

  it("fills the reviewer demo account from the sign-in page", async () => {
    const { getSession, login } = await import("../api");
    vi.mocked(getSession).mockResolvedValueOnce(null);
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: /Reviewer workspace/ }));
    expect(screen.getByLabelText("Username")).toHaveValue("admin");
    expect(screen.getByLabelText("Password")).toHaveValue("admin1234");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(login).toHaveBeenCalledWith("admin", "admin1234"));
  });

  it("warns reviewers when an upload may be a Bloom-filter duplicate", async () => {
    const { getSession, listCases } = await import("../api");
    vi.mocked(getSession).mockResolvedValueOnce({
      username: "admin", role: "admin", name: "Reviewer Admin",
    });
    vi.mocked(listCases).mockResolvedValueOnce([{
      ...acceptedCase,
      possible_duplicate_upload: true,
      status: "SEND_FOR_REVIEW",
    }]);
    render(<App />);

    fireEvent.click(await screen.findByText("synthetic-clean-001"));

    expect(await screen.findByRole("status"))
      .toHaveTextContent(/Bloom filters can produce false positives/);
    expect(screen.getByText(/Possible duplicate · verify/)).toBeInTheDocument();
  });
});
