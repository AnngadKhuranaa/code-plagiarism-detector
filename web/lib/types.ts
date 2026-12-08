// Mirrors backend/app/schemas.py. Keep the two in step by hand.

export type Role = "INSTRUCTOR" | "ADMIN";
export type Language = "CPP" | "PYTHON" | "JAVA";
export type ReviewStatus = "UNREVIEWED" | "CONFIRMED" | "CLEARED";
export type BatchStatus =
  | "QUEUED"
  | "EXTRACTING"
  | "PARSING"
  | "FINGERPRINTING"
  | "EMBEDDING"
  | "COMPARING"
  | "CLUSTERING"
  | "DONE"
  | "FAILED";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
}

export interface Course {
  id: number;
  name: string;
  code: string;
  term: string;
}

export interface AssignmentSummary {
  id: number;
  title: string;
  language: Language;
}

export interface CourseDetail extends Course {
  assignments: AssignmentSummary[];
}

export interface Thresholds {
  flag_threshold?: number | null;
}

export interface Assignment {
  id: number;
  course_id: number;
  title: string;
  language: Language;
  starter_code: string | null;
  thresholds: Thresholds | null;
}

export interface AssignmentCreate {
  title: string;
  language: Language;
  starter_code?: string | null;
  thresholds?: Thresholds | null;
}

export interface AssignmentPatch {
  title?: string;
  starter_code?: string | null;
  thresholds?: Thresholds | null;
}

export interface Batch {
  id: number;
  assignment_id: number;
  status: BatchStatus;
  progress: number;
  stage_message: string | null;
  error: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface PairStats {
  possible: number;
  checked: number;
  skipped: number;
  from_fingerprints: number;
  from_neighbours: number;
}

export interface BatchDetail extends Batch {
  submission_count: number;
  skipped_files: { path: string; reason: string }[];
  pairs: PairStats | null;
}

export interface ProgressEvent {
  status: BatchStatus;
  progress: number;
  stage_message: string | null;
  error: string | null;
}

export interface PairScores {
  winnow: number;
  ast: number | null;
  embed: number | null;
  final: number | null;
}

export interface PairSummary {
  id: number;
  sub_a: number;
  sub_b: number;
  student_a: string;
  student_b: string;
  scores: PairScores;
  flagged: boolean;
  review_status: ReviewStatus;
  review_note: string | null;
}

export interface PairPage {
  total: number;
  limit: number;
  offset: number;
  items: PairSummary[];
}

export type SortKey =
  | "final_score"
  | "-final_score"
  | "winnow_score"
  | "-winnow_score"
  | "ast_score"
  | "-ast_score"
  | "embed_score"
  | "-embed_score";

export interface PairQuery {
  flagged?: boolean;
  min_score?: number;
  review_status?: ReviewStatus;
  student?: string;
  sort?: SortKey;
  limit?: number;
  offset?: number;
}

export interface ClusterMember {
  id: number;
  student_key: string;
}

export interface ClusterEdge {
  pair_id: number;
  a: number;
  b: number;
  score: number | null;
}

export interface Cluster {
  id: number;
  size: number;
  max_score: number;
  members: ClusterMember[];
  edges: ClusterEdge[];
}

export interface HistogramBin {
  low: number;
  high: number;
  count: number;
}

export interface BatchStats {
  submissions: number;
  pairs: PairStats | null;
  flagged: number;
  clusters: number;
  review: Record<ReviewStatus, number>;
  histogram: HistogramBin[];
}
