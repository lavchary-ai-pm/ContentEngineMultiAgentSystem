export interface Source {
  id: string;
  batch_id: string;
  source_type: "youtube" | "article" | "text";
  url: string | null;
  title: string | null;
  word_count: number | null;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface Batch {
  id: string;
  source_count: number;
  drafts_generated: number;
  status: string;
  email_sent: boolean;
  created_at: string;
  completed_at: string | null;
  sources: Source[];
}

export interface Evaluation {
  id: string;
  revision_number: number;
  helpfulness: number | null;
  harmlessness: number | null;
  honesty: number | null;
  hook_strength: number | null;
  voice_match: number | null;
  engagement_potential: number | null;
  clarity: number | null;
  overall_score: number | null;
  decision: string | null;
  feedback: string | null;
  score_reasoning_json: string | null;
  created_at: string;
}

export interface AgentTraceItem {
  agent_name: string;
  output_summary: string | null;
  latency_ms: number | null;
  success: boolean;
  error_message: string | null;
  created_at: string;
}

export interface Draft {
  id: string;
  source_id: string;
  batch_id: string;
  angle_type: string | null;
  content: string;
  character_count: number;
  insights_used: string | null;
  revision_count: number;
  final_overall_score: number | null;
  final_scores_json: string | null;
  has_caveats: boolean;
  caveat_notes: string | null;
  status: string;
  pipeline_started_at: string | null;
  pipeline_completed_at: string | null;
  created_at: string;
  updated_at: string | null;
  source_title: string | null;
  source_type: string | null;
  evaluations: Evaluation[];
  agent_trace: AgentTraceItem[];
}

export interface StyleSettings {
  id: number;
  post_length: string;
  tone: string;
  content_angle: string;
  cta_style: string;
  emoji_usage: string;
  sentence_structure: string;
  never_use_keywords: string;
  voice_profile: string | null;
  email_recipient: string | null;
  app_url: string;
  updated_at: string | null;
}

export interface ExamplePost {
  id: string;
  content: string;
  label: string | null;
  word_count: number;
  is_active: boolean;
  sort_order: number;
  created_at: string;
}

export interface ExamplePostsResponse {
  examples: ExamplePost[];
  voice_profile: string | null;
  example_count: number;
}

export interface PipelineStats {
  total_sources: number;
  total_drafts: number;
  total_batches: number;
  input_to_draft_rate: number;
  input_to_approved_rate: number;
  first_pass_approval_rate: number;
  rejection_after_max_revisions_rate: number;
  avg_time_to_approval_seconds: number | null;
  avg_overall_score: number | null;
  avg_revision_rounds: number;
  user_edit_rate: number;
  avg_edits_per_draft: number;
}

export interface ScoreDistribution {
  green: number;
  yellow: number;
  red: number;
}

export interface CriterionAverage {
  criterion: string;
  average_score: number;
}

export interface AnglePerformance {
  angle_type: string;
  count: number;
  avg_score: number;
}

export interface RecentBatch {
  id: string;
  source_count: number;
  drafts_generated: number;
  avg_score: number | null;
  status: string;
  created_at: string;
  success_rate: number;
}

export interface SourceInput {
  source_type: "youtube" | "article" | "text";
  content: string;
  title?: string;
}
