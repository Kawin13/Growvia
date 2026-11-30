export type LearningFormat =
  | "one_on_one"
  | "group_study"
  | "project_based"
  | "async_review"
  | "flexible";

export type ProfileVisibility = "public" | "campus_only" | "private";
export type SkillDirection = "teach" | "learn";
export type SkillProficiency = "beginner" | "intermediate" | "advanced";

export interface SkillCategoryPublic {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  display_order: number;
  is_active: boolean;
}

export interface SkillPublic {
  id: string;
  slug: string;
  name: string;
  category: string;
  category_id?: string | null;
  description?: string | null;
  is_active?: boolean;
}

export interface UserSkillPublic {
  id: string;
  skill_id: string;
  direction: SkillDirection;
  proficiency: SkillProficiency;
  skill: SkillPublic;
  created_at: string;
}

export interface UserPublic {
  id: string;
  email: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  role: string;
  college_id: string | null;
  college_name: string | null;
  degree: string | null;
  branch: string | null;
  current_academic_year: number | null;
  graduation_year: number | null;
  city: string | null;
  state: string | null;
  preferred_language: string;
  bio: string | null;
  learning_goals: string | null;
  preferred_learning_format: LearningFormat;
  weekly_availability_hours: number;
  availability_notes: string | null;
  profile_visibility: ProfileVisibility;
  is_active: boolean;
  email_verified: boolean;
  college_verified: boolean;
  onboarding_completed: boolean;
  credit_balance?: number;
  has_password: boolean;
  google_linked: boolean;
  skills_offered: UserSkillPublic[];
  skills_wanted: UserSkillPublic[];
  created_at: string;
}

export interface PublicStudentProfile {
  id: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  college_id: string | null;
  college_name: string | null;
  college_verified: boolean;
  degree: string | null;
  branch: string | null;
  current_academic_year: number | null;
  graduation_year: number | null;
  city: string | null;
  state: string | null;
  preferred_language: string;
  bio: string | null;
  learning_goals: string | null;
  preferred_learning_format: LearningFormat;
  weekly_availability_hours: number;
  availability_notes: string | null;
  profile_visibility: ProfileVisibility;
  skills_offered: UserSkillPublic[];
  skills_wanted: UserSkillPublic[];
  verified_contributions_count: number;
  projects: Array<{ id?: string; title?: string }>;
  average_rating: number | null;
  reviews_count: number;
  achievements: string[];
  created_at: string;
}

export interface CollegePublic {
  id: string;
  name: string;
  short_name: string | null;
  city: string;
  state: string;
  institution_type: string;
  verification_status: string;
}

export interface CollegeFiltersResponse {
  states: string[];
  cities: string[];
}

export interface CollegeRequestPublic {
  id: string;
  requested_by: string;
  college_name: string;
  city: string;
  state: string;
  institution_type: string;
  official_website: string | null;
  status: string;
  reviewer_note: string | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserPublic;
}

export interface SessionInfo {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface AdminOverviewResponse {
  total_users: number;
  email_verified_users: number;
  college_verified_users?: number;
  active_users?: number;
  suspended_users?: number;
  completed_sessions_count?: number;
  pending_requests_count?: number;
  open_disputes_count?: number;
  open_reports_count?: number;
  total_credit_transactions?: number;
  total_credits_circulated?: number;
  pending_college_requests_count?: number;
  viewer_role: string;
}

export interface AdminStudentListItem {
  id: string;
  username: string;
  full_name: string;
  email: string;
  role: string;
  college_id: string | null;
  college_name: string | null;
  city: string | null;
  state: string | null;
  is_active: boolean;
  is_suspended: boolean;
  email_verified: boolean;
  college_verified: boolean;
  onboarding_completed: boolean;
  credit_balance: number;
  reports_against_count: number;
  created_at: string;
}

export interface AdminStudentDetail extends AdminStudentListItem {
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  bio: string | null;
  profile_visibility: string;
  completed_sessions_count: number;
  open_disputes_count: number;
  last_active_at: string;
}

export interface AdminReportPublic {
  id: string;
  reporter_id: string;
  reporter: PeerSummary | null;
  target_type: string;
  target_id: string;
  target_summary: string | null;
  target_owner: PeerSummary | null;
  reason: string;
  details: string | null;
  status: string;
  resolution_note: string | null;
  reviewed_by: string | null;
  reviewer: PeerSummary | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface ModerationHistoryEntry {
  id: string;
  entity_type: string;
  entity_id: string;
  actor_id: string | null;
  actor: PeerSummary | null;
  action: string;
  from_status: string | null;
  to_status: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AdminCollegeMergeResult {
  target_college_id: string;
  removed_college_id: string;
  reassigned_accounts: number;
  message: string;
}

export interface DiscoverStudentCard {
  id: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  college_id: string | null;
  college_name: string | null;
  college_verified: boolean;
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  city: string | null;
  state: string | null;
  preferred_language: string;
  preferred_learning_format: LearningFormat;
  weekly_availability_hours: number;
  availability_notes: string | null;
  skills_offered: UserSkillPublic[];
  skills_wanted: UserSkillPublic[];
  completed_sessions_count: number;
  average_rating: number | null;
  reviews_count: number;
  match_score: number | null;
  match_reasons: string[];
  last_active_at: string;
}

export interface BlockedUserInfo {
  blocked_id: string;
  username: string | null;
  full_name: string | null;
  created_at: string;
}

export type QuickHelpStatus = "open" | "in_progress" | "closed" | "cancelled" | "expired";
export type QuickHelpInterestStatus = "pending" | "accepted" | "rejected" | "withdrawn";
export type LearningRequestStatus =
  | "pending"
  | "accepted"
  | "scheduled"
  | "completed"
  | "rejected"
  | "cancelled"
  | "expired"
  | "disputed";

export interface PeerSummary {
  id: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  college_name: string | null;
  college_verified: boolean;
}

export interface QuickHelpInterestPublic {
  id: string;
  request_id: string;
  helper_id: string;
  helper: PeerSummary | null;
  message: string;
  proposed_date: string | null;
  status: QuickHelpInterestStatus;
  created_at: string;
}

export interface QuickHelpPublic {
  id: string;
  requester_id: string;
  requester: PeerSummary | null;
  skill_id: string;
  skill: SkillPublic;
  title: string;
  description: string;
  difficulty_level: SkillProficiency;
  preferred_format: LearningFormat;
  preferred_date: string | null;
  availability_notes: string | null;
  attachment_url: string | null;
  expires_at: string;
  status: QuickHelpStatus;
  credit_cost: number;
  accepted_interest_id: string | null;
  accepted_helper_id: string | null;
  interests_count: number;
  interests: QuickHelpInterestPublic[];
  viewer_has_expressed_interest: boolean;
  created_at: string;
  updated_at: string;
}

export interface LearningRequestPublic {
  id: string;
  requester_id: string;
  mentor_id: string;
  requester: PeerSummary | null;
  mentor: PeerSummary | null;
  skill_id: string;
  skill: SkillPublic;
  quick_help_id: string | null;
  skill_session_id: string | null;
  title: string;
  description: string;
  difficulty_level: SkillProficiency;
  preferred_format: LearningFormat;
  preferred_date: string | null;
  scheduled_start: string | null;
  session_duration_minutes: number;
  meeting_link: string | null;
  status: LearningRequestStatus;
  credit_cost: number;
  expires_at: string;
  learner_confirmed_completion: boolean;
  mentor_confirmed_completion: boolean;
  completion_requested_by: string | null;
  rejection_reason: string | null;
  cancellation_reason: string | null;
  dispute_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditLogPublic {
  id: string;
  entity_type: string;
  entity_id: string;
  actor_id: string | null;
  action: string;
  from_status: string | null;
  to_status: string | null;
  extra_metadata: Record<string, unknown>;
  created_at: string;
}

export interface NotificationPublic {
  id: string;
  user_id: string;
  event_type: string;
  title: string;
  body: string;
  entity_type: string | null;
  entity_id: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationPublic[];
  unread_count: number;
  total: number;
  page: number;
  page_size: number;
}

export type SessionFormat = "online" | "in_person";
export type SessionStatus =
  | "requested"
  | "scheduled"
  | "confirmed"
  | "completed"
  | "cancelled"
  | "disputed";
export type ConversationKind = "direct" | "session";

export interface LearningSessionPublic {
  id: string;
  mentor_id: string;
  learner_id: string;
  mentor: PeerSummary | null;
  learner: PeerSummary | null;
  skill_id: string | null;
  skill: SkillPublic | null;
  learning_request_id: string | null;
  title: string | null;
  agenda: string | null;
  duration_minutes: number;
  session_format: SessionFormat;
  meeting_link: string | null;
  location: string | null;
  status: SessionStatus;
  scheduled_start: string | null;
  scheduled_end: string | null;
  completed_at: string | null;
  learner_availability_confirmed: boolean;
  mentor_availability_confirmed: boolean;
  learner_completed: boolean;
  mentor_completed: boolean;
  credit_cost: number;
  cancellation_reason: string | null;
  dispute_reason: string | null;
  conversation_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatAttachmentPublic {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  attachment_url: string;
}

export interface MessagePublic {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender: PeerSummary | null;
  body: string;
  attachment_id: string | null;
  attachment_url: string | null;
  attachment_name: string | null;
  attachment_mime: string | null;
  attachment_size_bytes: number | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface ConversationPublic {
  id: string;
  kind: ConversationKind;
  participant_a_id: string;
  participant_b_id: string;
  peer: PeerSummary | null;
  session_id: string | null;
  last_message_at: string | null;
  last_message_preview: string | null;
  unread_count: number;
  created_at: string;
}

export interface CreditPolicyPublic {
  id: string;
  default_session_duration_minutes: number;
  teach_credits_per_session: number;
  learn_credits_per_session: number;
  starter_credits: number;
  updated_at: string;
}

export interface CreditWalletPublic {
  id: string;
  user_id: string;
  available_balance: number;
  held_balance: number;
  total_earned: number;
  total_spent: number;
  pending_transactions_count: number;
  created_at: string;
  updated_at: string;
}

export interface CreditLedgerTransactionPublic {
  id: string;
  wallet_id: string;
  counterpart_wallet_id: string | null;
  transaction_type: string;
  amount: number;
  balance_delta: number;
  held_delta: number;
  balance_after: number;
  held_after: number;
  reference_session_id: string | null;
  reference_request_id: string | null;
  status: string;
  description: string;
  reason: string | null;
  idempotency_key: string;
  actor_id: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface SessionDisputePublic {
  id: string;
  session_id: string | null;
  learning_request_id: string | null;
  opened_by: string;
  against_user_id: string;
  opener: PeerSummary | null;
  against_user: PeerSummary | null;
  reason: string;
  status: string;
  resolution_note: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface BadgeDefinitionPublic {
  id: string;
  slug: string;
  name: string;
  description: string;
  criteria_summary: string;
  tier: string;
}

export interface UserBadgePublic {
  id: string;
  badge: BadgeDefinitionPublic;
  awarded_at: string;
  evidence: Record<string, unknown>;
}

export interface ReputationSummaryPublic {
  user_id: string;
  reputation_score: number;
  completed_sessions_count: number;
  teaching_contributions_count: number;
  learning_sessions_count: number;
  cancelled_or_disputed_count: number;
  reliability_rate: number | null;
  reviews_count: number;
  average_overall_rating: number | null;
  average_teaching_quality: number | null;
  average_communication: number | null;
  average_reliability: number | null;
  verified_achievements_count: number;
  earned_badges_count: number;
  badges: UserBadgePublic[];
}

export interface SessionReviewDetailedPublic {
  id: string;
  session_id: string;
  reviewer: PeerSummary | null;
  rating: number;
  teaching_quality: number;
  communication: number;
  reliability: number;
  comment: string | null;
  created_at: string;
}

export interface VerifiedContributionPublic {
  session_id: string;
  title: string;
  skill_name: string | null;
  duration_minutes: number;
  completed_at: string;
  learner_name: string | null;
}

export type PortfolioItemType =
  | "project"
  | "certification"
  | "achievement"
  | "learning_milestone"
  | "completed_challenge";

export interface PortfolioItemPublic {
  id: string;
  user_id: string;
  item_type: PortfolioItemType;
  title: string;
  description: string;
  organization_or_issuer: string | null;
  external_url: string | null;
  skill_id: string | null;
  skill: SkillPublic | null;
  achieved_at: string | null;
  is_public: boolean;
  verification_status: string;
  created_at: string;
  updated_at: string;
}

export interface PublicPortfolioBundle {
  user_id: string;
  username: string;
  full_name: string;
  avatar_url: string | null;
  college_name: string | null;
  college_verified: boolean;
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  city: string | null;
  state: string | null;
  bio: string | null;
  profile_visibility: string;
  share_path: string;
  skills_offered: UserSkillPublic[];
  skills_wanted: UserSkillPublic[];
  reputation: ReputationSummaryPublic;
  verified_contributions: VerifiedContributionPublic[];
  reviews: SessionReviewDetailedPublic[];
  items: PortfolioItemPublic[];
}

export type ChallengeCategory =
  | "programming"
  | "sql"
  | "aptitude"
  | "communication"
  | "ui_ux"
  | "ai_data_science"
  | "problem_solving";

export type ChallengeDifficulty = "beginner" | "intermediate" | "advanced";
export type ChallengeEvaluationType = "objective" | "subjective";
export type ChallengeStatus = "draft" | "published" | "archived";
export type SubmissionStatus = "pending_review" | "passed" | "needs_revision";

export interface ChallengeSubmissionPublic {
  id: string;
  challenge_id: string;
  challenge_title: string | null;
  challenge_category: string | null;
  student_id: string;
  student: PeerSummary | null;
  answer_text: string | null;
  attachment_url: string | null;
  status: SubmissionStatus;
  score: number | null;
  reviewer_id: string | null;
  reviewer_feedback: string | null;
  reviewed_at: string | null;
  credits_awarded: number;
  ledger_transaction_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SkillChallengePublic {
  id: string;
  title: string;
  category: ChallengeCategory;
  difficulty: ChallengeDifficulty;
  instructions: string;
  evaluation_type: ChallengeEvaluationType;
  objective_options: string[] | null;
  credit_reward: number;
  status: ChallengeStatus;
  available_from: string | null;
  available_until: string | null;
  my_submission: ChallengeSubmissionPublic | null;
  created_at: string;
}

export interface SkillChallengeAdminPublic extends SkillChallengePublic {
  objective_answer: string | null;
  submissions_count: number;
  pending_reviews_count: number;
}

export interface DailyActivityEntry {
  id: string;
  kind: string;
  title: string;
  detail: string | null;
  created_at: string;
}

export interface DailyDashboardResponse {
  credit_balance: number;
  held_balance: number;
  unread_messages_count: number;
  unread_notifications_count: number;
  relevant_quick_help: QuickHelpPublic[];
  incoming_learning_requests: LearningRequestPublic[];
  suggested_students: DiscoverStudentCard[];
  pending_sessions: LearningSessionPublic[];
  recent_conversations: ConversationPublic[];
  available_challenges: SkillChallengePublic[];
  recent_transactions: CreditLedgerTransactionPublic[];
  recent_activity: DailyActivityEntry[];
}

export interface NotificationPreferencePublic {
  in_app_messages: boolean;
  in_app_sessions: boolean;
  in_app_requests: boolean;
  in_app_challenges: boolean;
  in_app_credits: boolean;
  email_notifications_enabled: boolean;
  email_provider_configured: boolean;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: {
      fields?: Array<{ field: string; message: string; type: string }>;
      [key: string]: unknown;
    };
    request_id?: string;
  };
}
