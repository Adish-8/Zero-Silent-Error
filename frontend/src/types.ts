export type DecisionStatus = "ACCEPT" | "SEND_FOR_REVIEW" | "ABSTAIN";

export interface ExtractedField {
  value: string | null;
  page_number: number | null;
  confidence: number;
  source_bbox: number[] | null;
  pass1_match: boolean;
  pass2_match: boolean;
  decision_status: DecisionStatus;
}

export interface RuleOutcome {
  rule_id: string;
  passed: boolean;
  status: DecisionStatus;
  explanation: string;
}

export interface ClaimData {
  claimant_name: string | null;
  deceased_name: string | null;
  ppo_number: string | null;
  pension_amount: string | null;
  account_number: string | null;
  ifsc: string | null;
  death_date: string | null;
  raw_ocr: string;
}

export interface Case {
  id: string;
  owner_id: string;
  status: DecisionStatus;
  possible_duplicate_upload?: boolean;
  risk_level: "low" | "medium" | "high";
  fields: Record<string, ExtractedField>;
  rules: RuleOutcome[];
  pass1: ClaimData;
  pass2: ClaimData;
  documents: string[];
  blur_variance: number;
  skew_angle: number;
  prompt_injection: boolean;
  model_version: string;
  prompt_version: string;
  rule_version: string;
  created_at: string;
  audit: Array<Record<string, string>>;
}
