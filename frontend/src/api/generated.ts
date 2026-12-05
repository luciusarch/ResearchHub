// Generated from docs/evidence/RH-023/openapi.json. Run npm run contract:generate.

export type ApiSchemas = {
  AccessTokenResponse: { access_token: string; expires_in: number; token_type?: "bearer" }
  Account: { created_at: string; display_name: string; id: string; is_active: boolean; roles: Array<"admin" | "student" | "advisor" | "coordinator" | "evaluator" | "auditor"> }
  AccountStatus: { expected_active: boolean; is_active: boolean }
  AddMember: { candidate_id: string }
  AdminSummary: { accounts: number; active_accounts: number; active_admins: number; role_counts: Array<ApiSchemas["RoleCount"]> }
  AnalyticsCurrency: { allocated_amount: string; approved_amount: string; currency: string; pending_amount: string; project_count: number; remaining_amount: string }
  AnalyticsProject: { accepted_count: number | null; allocated_amount: string | null; application_count: number | null; approved_amount: string | null; currency: string | null; done_count: number | null; eligible_count: number | null; id: string; pending_amount: string | null; progress_pct: string | null; published_avg_score: string | null; remaining_amount: string | null; status: "planning" | "active" | "completed" | "archived"; title: string; utilization_pct: string | null }
  AnalyticsSummary: { acceptance_pct: string | null; accepted_count: number; application_count: number; done_count: number; eligible_count: number; finance_by_currency: Array<ApiSchemas["AnalyticsCurrency"]>; finance_project_count: number; progress_pct: string | null; progress_project_count: number; project_count: number; projects_by_status: Partial<Record<"planning" | "active" | "completed" | "archived", number>>; success_project_count: number }
  Application: { id: string; opportunity_id: string; project_id: string; status: "submitted" | "under_review" | "accepted" | "rejected" | "withdrawn"; submitted_at: string }
  ApplicationSubmitted: { application_id: string }
  AppliedStatus: { applied_status: "todo" | "in_progress" | "review" | "done" | "cancelled" | "archived" }
  AssignedMentorProject: { project_id: string; status: "planning" | "active" | "completed" | "archived"; title: string }
  AuditEvent: { action: "project_created" | "application_submitted" | "member_added" | "task_status_changed" | "expense_approved" | "user_role_assigned" | "user_role_revoked" | "user_account_status_changed" | "password_changed"; actor_id: string; entity_id: string; entity_type: "project" | "application" | "task" | "expense" | "user"; id: string; occurred_at: string }
  BenchCase: { baseline_ms: number; configuration: "baseline" | "optimized" | "application" | "audit_brin" | "audit_btree" | "expense" | "kanban" | "member" | "membership" | "mentor" | "opportunity" | "page" | "skill"; description: string; distribution: "balanced" | "skewed"; environment: "cloud" | "windows"; equivalent: boolean; indexes: Array<ApiSchemas["BenchIndex"]>; iqr_ms: number; max_ms: number; median_ms: number; min_ms: number; planning_ms: number; reduction_percent: number | null; scale: "small" | "medium" | "large"; scenario_key: string; shared_hit: number | null; shared_read: number | null; speedup: number | null; workload: "Q01" | "Q01K" | "Q01R" | "Q02" | "Q03" | "Q04" | "Q04R" | "Q05" | "Q06" | "Q07" | "Q08" | "Q09" | "Q10" | "Q11" }
  BenchEnvironment: { candidates: number; datasets: number; environment: "cloud" | "windows"; postgres: string; read_blocks: number; repetitions: number; retained: number; source_sha256: string; warmups: number; workloads: number; write_blocks: number }
  BenchIndex: { build_ms: number; bytes: number; name: string; relation: string }
  BenchPage: { experiment: ApiSchemas["BenchEnvironment"]; items: Array<ApiSchemas["BenchCase"]>; next_offset: number | null; source?: "archived_benchmark" }
  BenchPlan: { case: ApiSchemas["BenchCase"]; root: ApiSchemas["PlanNode"]; source?: "archived_benchmark" }
  Budget: { allocated_amount: string; approved_amount: string; currency: string; pending_amount: string; project_id: string; remaining_amount: string; utilization_pct: string }
  Candidate: { display_name: string; explanation: ApiSchemas["Explanation"]; total_score: string; user_id: string }
  CatalogColumn: { data_type: string; foreign_key: boolean; name: string; nullable: boolean; primary_key: boolean; unique_single: boolean }
  CatalogConstraint: { columns: Array<string>; deferrable: boolean; initially_deferred: boolean; kind: "PRIMARY KEY" | "FOREIGN KEY" | "UNIQUE" | "NOT NULL" | "CHECK" | "CONSTRAINT TRIGGER"; name: string; schema_name?: "public"; table_name: string; target_columns: Array<string>; target_schema: "public" | null; target_table: string | null }
  CatalogIndex: { bytes: number | null; columns: Array<string | null>; method: string; name: string; partial: boolean; primary: boolean; ready: boolean; rh011_retained: boolean; schema_name?: "public"; table_name: string; unique: boolean; valid: boolean }
  CatalogObject: { criterion: string; description: string; kind: "procedure" | "view" | "function"; module: string; name: string; parameters: Array<ApiSchemas["CatalogParameter"]>; return_type: string | null; schema_name?: "public"; security_definer: boolean | null }
  CatalogOverview: { at_head: boolean; checks: number; constraint_triggers: number; expected_head: string; force_rls_tables: number; foreign_keys: number; functions: number; indexes: number; not_null: number; partial_unique_indexes: number; postgres: string; primary_keys: number; procedures: number; revision: string; rls_tables: number; source?: "live_catalog"; tables: number; unique_constraints: number; views: number }
  CatalogParameter: { data_type: string; mode: string }
  CatalogPolicy: { command: "SELECT" | "INSERT" | "UPDATE" | "DELETE" | "ALL"; name: string; table_name: string }
  CatalogRole: { bypass_rls: boolean; login: boolean; name: string }
  CatalogSecurity: { policies: Array<ApiSchemas["CatalogPolicy"]>; roles: Array<ApiSchemas["CatalogRole"]> }
  CatalogSnapshot: { constraints: Array<ApiSchemas["CatalogConstraint"]>; indexes: Array<ApiSchemas["CatalogIndex"]>; objects: Array<ApiSchemas["CatalogObject"]>; overview: ApiSchemas["CatalogOverview"]; security: ApiSchemas["CatalogSecurity"]; tables: Array<ApiSchemas["CatalogTable"]> }
  CatalogTable: { columns: Array<ApiSchemas["CatalogColumn"]>; description: string; force_rls: boolean; name: string; rls: boolean; schema_name?: "public" }
  ChangeResult: { changed?: true }
  CompletedMentorFeedback: { feedback: string | null; scheduled_at: string; session_id: string }
  Consent: { version: number }
  ConsentResult: { changed: boolean; profile: ApiSchemas["Profile"] }
  CreateProject: { independent_team_limit?: number | null; opportunity_id?: string | null; starts_at: string; summary: string; target_end_at?: string | null; title: string }
  Dashboard: { budgets_by_currency: Array<ApiSchemas["DeskFinance"]>; open_opportunity_count: number; project_progress: Array<ApiSchemas["Progress"]>; upcoming_tasks: Array<ApiSchemas["Task"]>; visible_active_project_count: number; visible_open_task_count: number; visible_projects_by_status: Partial<Record<"planning" | "active" | "completed" | "archived", number>> }
  DeskFinance: { allocated_amount: string; approved_amount: string; currency: string; pending_amount: string; remaining_amount: string }
  ErrorResponse: { code: string; message: string }
  ExpectedSessionVersion: { expected_version: string }
  Expense: { amount: string; category: string; currency: string; decided_at: string | null; id: string; status: "pending" | "approved" | "rejected" | "cancelled"; submitted_at: string }
  ExpenseApproved: { expense_status: "approved"; remaining_amount: string }
  Explanation: { availability_score: string; coverage_score: string; covered_slots: string; experience_score: string; interest_score: string; matched_skills: Array<ApiSchemas["MatchedSkill"]>; total_gap: string }
  Identity: { display_name: string; id: number; is_active: boolean; roles: Array<string> }
  Input: Record<string, never>
  LibraryPage: { can_write: boolean; has_more: boolean; items: Array<ApiSchemas["VersionedResource"]>; next_cursor?: string | null; next_offset?: number | null }
  Liveness: { status?: "alive" }
  ManagedMentorSession: { advisor_id: string; feedback: string | null; id: string; project_id: string; scheduled_at: string; session_version: string; status: "scheduled" | "completed" | "cancelled" }
  MaskedProfile: { display_name: string; masked_email: string | null; masked_phone: string | null; user_id: string }
  MatchedSkill: { gap: number; skill_id: string; skill_label: string }
  Member: { display_name: string | null; joined_at: string; member_role: "leader" | "member"; user_id: string }
  MemberAdded: { member_user_id: string }
  MentorChanged: { session_version: string }
  MentorComplete: { expected_version: string; feedback?: string | null }
  MentorReschedule: { expected_version: string; scheduled_at: string }
  MentorSchedule: { scheduled_at: string }
  MentorScheduled: { session_id: string; session_version: string }
  MentorSession: { advisor_id: string; feedback: string | null; id: string; project_id: string; scheduled_at: string; status: "scheduled" | "completed" | "cancelled" }
  MentorWorkload: { active_project_count: number; advisor_id: string; upcoming_session_count: number }
  Milestone: { due_at: string; id: string; status: "open" | "done" | "cancelled"; title: string }
  Opportunity: { category: string; closes_at: string; eligibility_text?: string | null; max_team_size: number; opens_at?: string | null; opportunity_id: string; organizer: string; status?: "draft" | "open" | "closed" | null; title: string }
  Page_Account_: { has_more: boolean; items: Array<ApiSchemas["Account"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_AnalyticsProject_: { has_more: boolean; items: Array<ApiSchemas["AnalyticsProject"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Application_: { has_more: boolean; items: Array<ApiSchemas["Application"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_AssignedMentorProject_: { has_more: boolean; items: Array<ApiSchemas["AssignedMentorProject"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_AuditEvent_: { has_more: boolean; items: Array<ApiSchemas["AuditEvent"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_CompletedMentorFeedback_: { has_more: boolean; items: Array<ApiSchemas["CompletedMentorFeedback"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Expense_: { has_more: boolean; items: Array<ApiSchemas["Expense"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_ManagedMentorSession_: { has_more: boolean; items: Array<ApiSchemas["ManagedMentorSession"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_MaskedProfile_: { has_more: boolean; items: Array<ApiSchemas["MaskedProfile"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Member_: { has_more: boolean; items: Array<ApiSchemas["Member"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_MentorSession_: { has_more: boolean; items: Array<ApiSchemas["MentorSession"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_MentorWorkload_: { has_more: boolean; items: Array<ApiSchemas["MentorWorkload"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Milestone_: { has_more: boolean; items: Array<ApiSchemas["Milestone"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Opportunity_: { has_more: boolean; items: Array<ApiSchemas["Opportunity"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_ProjectSkill_: { has_more: boolean; items: Array<ApiSchemas["ProjectSkill"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Project_: { has_more: boolean; items: Array<ApiSchemas["Project"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_ResearchResource_: { has_more: boolean; items: Array<ApiSchemas["ResearchResource"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Skill_: { has_more: boolean; items: Array<ApiSchemas["Skill"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_StudentSkill_: { has_more: boolean; items: Array<ApiSchemas["StudentSkill"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Task_: { has_more: boolean; items: Array<ApiSchemas["Task"]>; next_cursor?: string | null; next_offset?: number | null }
  Page_Workload_: { has_more: boolean; items: Array<ApiSchemas["Workload"]>; next_cursor?: string | null; next_offset?: number | null }
  PasswordChange: { current_password: string; email: string; new_password: string }
  PlanNode: { actual_rows?: number | null; children: Array<ApiSchemas["PlanNode"]>; heap_fetches?: number | null; index?: string | null; loops?: number | null; node_type: string; plan_rows?: number | null; relation?: string | null; shared_hit?: number | null; shared_read?: number | null; startup_cost?: number | null; temp_read?: number | null; temp_written?: number | null; total_cost?: number | null }
  Preferences: { availability_hours: string | null; experience_count: number | null; interest_category: string | null }
  Profile: { availability_hours: string | null; consent_granted_at: string | null; consent_version: number | null; consent_withdrawn_at: string | null; current_consent_version: number; experience_count: number | null; interest_category: string | null; participating: boolean }
  Progress: { done_count: number; eligible_count: number; progress_pct: string; project_id: string }
  Project: { created_at: string; id: string; opportunity_id: string | null; starts_at: string; status: "planning" | "active" | "completed" | "archived"; summary: string; target_end_at: string | null; title: string }
  ProjectCreated: { project_id: string }
  ProjectDetail: { created_at: string; id: string; opportunity_id: string | null; progress_pct: string | null; published_avg_score: string | null; remaining_amount: string | null; starts_at: string; status: "planning" | "active" | "completed" | "archived"; summary: string; target_end_at: string | null; title: string }
  ProjectSkill: { label: string; required_count: number; required_level: number; skill_id: string }
  Readiness: { status: "ready" | "unavailable" }
  RecommendationContext: { active_members: number; capacity: number; project_id: string; remaining_capacity: number; required_skills: Array<ApiSchemas["RequiredSkill"]>; total_gap: string }
  Recommendations: { items: Array<ApiSchemas["Candidate"]> }
  RequiredSkill: { gap: number; qualified_active_members: string; required_members: number; required_proficiency: number; skill_id: string; skill_label: string }
  ResearchResource: { doi: string | null; id: string; notes: string | null; title: string; url: string | null }
  ResourceCreate: { doi?: string | null; notes?: string | null; title: string; url?: string | null }
  ResourceCreated: { edit_version: string; resource_id: string }
  ResourceEdit: { expected_version: string; notes?: string | null; title: string; url?: string | null }
  ResourceEdited: { edit_version: string }
  Role: { code: "admin" | "student" | "advisor" | "coordinator" | "evaluator" | "auditor"; id: string }
  RoleChange: { assigned: boolean; role: "admin" | "student" | "advisor" | "coordinator" | "evaluator" | "auditor" }
  RoleCount: { accounts: number; role: "admin" | "student" | "advisor" | "coordinator" | "evaluator" | "auditor" }
  Skill: { code: string; id: string; label: string }
  StudentSkill: { proficiency: number; skill_id: string; skill_label: string }
  Success: { accepted_count: number; application_count: number; project_id: string; published_avg_score: string | null }
  Task: { assignee_id: string | null; completed_at: string | null; due_at: string | null; id: string; milestone_id: string | null; priority: "low" | "normal" | "high"; project_id: string; status: "todo" | "in_progress" | "review" | "done" | "cancelled" | "archived"; title: string; updated_at: string }
  UpdateStatus: { expected_status: "todo" | "in_progress" | "review" | "done" | "cancelled" | "archived"; new_status: "todo" | "in_progress" | "review" | "done" | "cancelled" | "archived" }
  VersionedResource: { doi: string | null; edit_version: string; id: string; notes: string | null; title: string; url: string | null }
  Workload: { done_count: number; open_count: number; project_id: string; user_id: string }
}

export type ApiOperations = {
  list_admin_audit_events: { input: { query?: { limit?: number; offset?: number; action?: "project_created" | "application_submitted" | "member_added" | "task_status_changed" | "expense_approved" | "user_role_assigned" | "user_role_revoked" | "user_account_status_changed" | "password_changed" | null; entity_type?: "project" | "application" | "task" | "expense" | "user" | null; actor_id?: string | null; occurred_from?: string | null; occurred_to?: string | null } }; result: ApiSchemas["Page_AuditEvent_"] }
  list_admin_roles: { input: Record<string, never>; result: Array<ApiSchemas["Role"]> }
  get_admin_summary: { input: Record<string, never>; result: ApiSchemas["AdminSummary"] }
  list_admin_accounts: { input: { query?: { limit?: number; offset?: number; q?: string | null; user_id?: string | null; is_active?: boolean | null; role?: "admin" | "student" | "advisor" | "coordinator" | "evaluator" | "auditor" | null } }; result: ApiSchemas["Page_Account_"] }
  get_admin_account: { input: { path: { user_id: string } }; result: ApiSchemas["Account"] }
  set_admin_account_role: { input: { path: { user_id: string }; body: ApiSchemas["RoleChange"] }; result: ApiSchemas["ChangeResult"] }
  set_admin_account_status: { input: { path: { user_id: string }; body: ApiSchemas["AccountStatus"] }; result: ApiSchemas["ChangeResult"] }
  list_analytics_projects: { input: { query?: { limit?: number; offset?: number; q?: string | null; status?: "planning" | "active" | "completed" | "archived" | null } }; result: ApiSchemas["Page_AnalyticsProject_"] }
  get_analytics_summary: { input: Record<string, never>; result: ApiSchemas["AnalyticsSummary"] }
  list_applications: { input: { query?: { limit?: number; offset?: number; status?: "submitted" | "under_review" | "accepted" | "rejected" | "withdrawn" | null; project_id?: string | null } }; result: ApiSchemas["Page_Application_"] }
  get_application: { input: { path: { application_id: string } }; result: ApiSchemas["Application"] }
  login_api_v1_auth_login_post: { input: { body: { email: string; password: string } }; result: ApiSchemas["AccessTokenResponse"] }
  me_api_v1_auth_me_get: { input: Record<string, never>; result: ApiSchemas["Identity"] }
  get_dashboard_summary: { input: Record<string, never>; result: ApiSchemas["Dashboard"] }
  approve_expense: { input: { path: { expense_id: string }; body?: ApiSchemas["Input"] }; result: ApiSchemas["ExpenseApproved"] }
  change_own_password: { input: { body: ApiSchemas["PasswordChange"] }; result: ApiSchemas["ChangeResult"] }
  list_own_skills: { input: { query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_StudentSkill_"] }
  list_mentor_assigned_projects: { input: { query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_AssignedMentorProject_"] }
  list_managed_mentor_sessions: { input: { query?: { limit?: number; offset?: number; window?: "all" | "upcoming" } }; result: ApiSchemas["Page_ManagedMentorSession_"] }
  list_mentor_sessions: { input: { query?: { limit?: number; offset?: number; window?: "all" | "upcoming" } }; result: ApiSchemas["Page_MentorSession_"] }
  list_mentor_workload: { input: { query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_MentorWorkload_"] }
  list_observatory_benchmarks: { input: { query?: { limit?: number; offset?: number; environment?: "cloud" | "windows"; scale?: "small" | "medium" | "large" | null; distribution?: "balanced" | "skewed" | null; workload?: "Q01" | "Q01K" | "Q01R" | "Q02" | "Q03" | "Q04" | "Q04R" | "Q05" | "Q06" | "Q07" | "Q08" | "Q09" | "Q10" | "Q11" | null; configuration?: "baseline" | "optimized" | "application" | "audit_brin" | "audit_btree" | "expense" | "kanban" | "member" | "membership" | "mentor" | "opportunity" | "page" | "skill" | null } }; result: ApiSchemas["BenchPage"] }
  get_observatory_catalog: { input: Record<string, never>; result: ApiSchemas["CatalogSnapshot"] }
  get_observatory_plan: { input: { path: { scenario_id: string } }; result: ApiSchemas["BenchPlan"] }
  list_opportunities: { input: { query?: { limit?: number; offset?: number; q?: string | null; category?: string | null; scope?: "published" | "owned" } }; result: ApiSchemas["Page_Opportunity_"] }
  get_opportunity: { input: { path: { opportunity_id: string }; query?: { scope?: "published" | "owned" } }; result: ApiSchemas["Opportunity"] }
  list_projects: { input: { query?: { limit?: number; offset?: number; q?: string | null; status?: "planning" | "active" | "completed" | "archived" | null } }; result: ApiSchemas["Page_Project_"] }
  create_project: { input: { body: ApiSchemas["CreateProject"] }; result: ApiSchemas["ProjectCreated"] }
  get_project: { input: { path: { project_id: string } }; result: ApiSchemas["ProjectDetail"] }
  submit_application: { input: { path: { project_id: string }; body?: ApiSchemas["Input"] }; result: ApiSchemas["ApplicationSubmitted"] }
  get_project_budget: { input: { path: { project_id: string } }; result: ApiSchemas["Budget"] }
  list_project_expenses: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number; status?: "pending" | "approved" | "rejected" | "cancelled" | null } }; result: ApiSchemas["Page_Expense_"] }
  list_library_resources: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number; q?: string | null } }; result: ApiSchemas["LibraryPage"] }
  list_project_members: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_Member_"] }
  add_project_member: { input: { path: { project_id: string }; body: ApiSchemas["AddMember"] }; result: ApiSchemas["MemberAdded"] }
  list_completed_mentor_feedback: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_CompletedMentorFeedback_"] }
  schedule_mentor_session: { input: { path: { project_id: string }; body: ApiSchemas["MentorSchedule"] }; result: ApiSchemas["MentorScheduled"] }
  cancel_mentor_session: { input: { path: { project_id: string; session_id: string }; body: ApiSchemas["ExpectedSessionVersion"] }; result: ApiSchemas["MentorChanged"] }
  complete_mentor_session: { input: { path: { project_id: string; session_id: string }; body: ApiSchemas["MentorComplete"] }; result: ApiSchemas["MentorChanged"] }
  reschedule_mentor_session: { input: { path: { project_id: string; session_id: string }; body: ApiSchemas["MentorReschedule"] }; result: ApiSchemas["MentorChanged"] }
  list_project_milestones: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_Milestone_"] }
  get_project_progress: { input: { path: { project_id: string } }; result: ApiSchemas["Progress"] }
  get_recommendation_context: { input: { path: { project_id: string } }; result: ApiSchemas["RecommendationContext"] }
  list_team_recommendations: { input: { path: { project_id: string }; query?: { limit?: number } }; result: ApiSchemas["Recommendations"] }
  get_team_compatibility: { input: { path: { project_id: string; candidate_id: string } }; result: ApiSchemas["Candidate"] }
  list_project_resources: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number; q?: string | null } }; result: ApiSchemas["Page_ResearchResource_"] }
  create_research_resource: { input: { path: { project_id: string }; body: ApiSchemas["ResourceCreate"] }; result: ApiSchemas["ResourceCreated"] }
  edit_research_resource: { input: { path: { project_id: string; resource_id: string }; body: ApiSchemas["ResourceEdit"] }; result: ApiSchemas["ResourceEdited"] }
  list_project_skills: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_ProjectSkill_"] }
  get_project_success: { input: { path: { project_id: string } }; result: ApiSchemas["Success"] }
  list_project_tasks: { input: { path: { project_id: string }; query?: { limit?: number; status?: "todo" | "in_progress" | "review" | "done" | "cancelled" | "archived" | null; priority?: "low" | "normal" | "high" | null; assignee_id?: string | null; milestone_id?: string | null; due_from?: string | null; due_to?: string | null; cursor?: string | null } }; result: ApiSchemas["Page_Task_"] }
  list_project_workload: { input: { path: { project_id: string }; query?: { limit?: number; offset?: number } }; result: ApiSchemas["Page_Workload_"] }
  list_skills: { input: { query?: { limit?: number; offset?: number; q?: string | null } }; result: ApiSchemas["Page_Skill_"] }
  list_masked_students: { input: { query?: { limit?: number; offset?: number; q?: string | null } }; result: ApiSchemas["Page_MaskedProfile_"] }
  get_task: { input: { path: { task_id: string } }; result: ApiSchemas["Task"] }
  update_task_status: { input: { path: { task_id: string }; body: ApiSchemas["UpdateStatus"] }; result: ApiSchemas["AppliedStatus"] }
  grant_recommendation_consent: { input: { body: ApiSchemas["Consent"] }; result: ApiSchemas["ConsentResult"] }
  update_recommendation_preferences: { input: { body: ApiSchemas["Preferences"] }; result: ApiSchemas["Profile"] }
  get_recommendation_profile: { input: Record<string, never>; result: ApiSchemas["Profile"] }
  withdraw_recommendation_consent: { input: { body: ApiSchemas["Input"] }; result: ApiSchemas["ConsentResult"] }
}

export const operations = {
  list_admin_audit_events: ["GET","/api/v1/admin/audit-events",200,["ref","Page_AuditEvent_"]],
  list_admin_roles: ["GET","/api/v1/admin/roles",200,["array",["ref","Role"]]],
  get_admin_summary: ["GET","/api/v1/admin/summary",200,["ref","AdminSummary"]],
  list_admin_accounts: ["GET","/api/v1/admin/users",200,["ref","Page_Account_"]],
  get_admin_account: ["GET","/api/v1/admin/users/{user_id}",200,["ref","Account"]],
  set_admin_account_role: ["POST","/api/v1/admin/users/{user_id}/roles",200,["ref","ChangeResult"]],
  set_admin_account_status: ["PATCH","/api/v1/admin/users/{user_id}/status",200,["ref","ChangeResult"]],
  list_analytics_projects: ["GET","/api/v1/analytics/projects",200,["ref","Page_AnalyticsProject_"]],
  get_analytics_summary: ["GET","/api/v1/analytics/summary",200,["ref","AnalyticsSummary"]],
  list_applications: ["GET","/api/v1/applications",200,["ref","Page_Application_"]],
  get_application: ["GET","/api/v1/applications/{application_id}",200,["ref","Application"]],
  login_api_v1_auth_login_post: ["POST","/api/v1/auth/login",200,["ref","AccessTokenResponse"]],
  me_api_v1_auth_me_get: ["GET","/api/v1/auth/me",200,["ref","Identity"]],
  get_dashboard_summary: ["GET","/api/v1/dashboard/summary",200,["ref","Dashboard"]],
  approve_expense: ["POST","/api/v1/expenses/{expense_id}/approve",200,["ref","ExpenseApproved"]],
  change_own_password: ["POST","/api/v1/me/password",200,["ref","ChangeResult"]],
  list_own_skills: ["GET","/api/v1/me/skills",200,["ref","Page_StudentSkill_"]],
  list_mentor_assigned_projects: ["GET","/api/v1/mentor/assigned-projects",200,["ref","Page_AssignedMentorProject_"]],
  list_managed_mentor_sessions: ["GET","/api/v1/mentor/managed-sessions",200,["ref","Page_ManagedMentorSession_"]],
  list_mentor_sessions: ["GET","/api/v1/mentor/sessions",200,["ref","Page_MentorSession_"]],
  list_mentor_workload: ["GET","/api/v1/mentor/workload",200,["ref","Page_MentorWorkload_"]],
  list_observatory_benchmarks: ["GET","/api/v1/observatory/benchmarks",200,["ref","BenchPage"]],
  get_observatory_catalog: ["GET","/api/v1/observatory/catalog",200,["ref","CatalogSnapshot"]],
  get_observatory_plan: ["GET","/api/v1/observatory/plans/{scenario_id}",200,["ref","BenchPlan"]],
  list_opportunities: ["GET","/api/v1/opportunities",200,["ref","Page_Opportunity_"]],
  get_opportunity: ["GET","/api/v1/opportunities/{opportunity_id}",200,["ref","Opportunity"]],
  list_projects: ["GET","/api/v1/projects",200,["ref","Page_Project_"]],
  create_project: ["POST","/api/v1/projects",201,["ref","ProjectCreated"]],
  get_project: ["GET","/api/v1/projects/{project_id}",200,["ref","ProjectDetail"]],
  submit_application: ["POST","/api/v1/projects/{project_id}/applications",201,["ref","ApplicationSubmitted"]],
  get_project_budget: ["GET","/api/v1/projects/{project_id}/budget",200,["ref","Budget"]],
  list_project_expenses: ["GET","/api/v1/projects/{project_id}/expenses",200,["ref","Page_Expense_"]],
  list_library_resources: ["GET","/api/v1/projects/{project_id}/library-resources",200,["ref","LibraryPage"]],
  list_project_members: ["GET","/api/v1/projects/{project_id}/members",200,["ref","Page_Member_"]],
  add_project_member: ["POST","/api/v1/projects/{project_id}/members",200,["ref","MemberAdded"]],
  list_completed_mentor_feedback: ["GET","/api/v1/projects/{project_id}/mentor-feedback",200,["ref","Page_CompletedMentorFeedback_"]],
  schedule_mentor_session: ["POST","/api/v1/projects/{project_id}/mentor-sessions",201,["ref","MentorScheduled"]],
  cancel_mentor_session: ["POST","/api/v1/projects/{project_id}/mentor-sessions/{session_id}/cancel",200,["ref","MentorChanged"]],
  complete_mentor_session: ["POST","/api/v1/projects/{project_id}/mentor-sessions/{session_id}/complete",200,["ref","MentorChanged"]],
  reschedule_mentor_session: ["PATCH","/api/v1/projects/{project_id}/mentor-sessions/{session_id}/reschedule",200,["ref","MentorChanged"]],
  list_project_milestones: ["GET","/api/v1/projects/{project_id}/milestones",200,["ref","Page_Milestone_"]],
  get_project_progress: ["GET","/api/v1/projects/{project_id}/progress",200,["ref","Progress"]],
  get_recommendation_context: ["GET","/api/v1/projects/{project_id}/recommendation-context",200,["ref","RecommendationContext"]],
  list_team_recommendations: ["GET","/api/v1/projects/{project_id}/recommendations",200,["ref","Recommendations"]],
  get_team_compatibility: ["GET","/api/v1/projects/{project_id}/recommendations/{candidate_id}",200,["ref","Candidate"]],
  list_project_resources: ["GET","/api/v1/projects/{project_id}/resources",200,["ref","Page_ResearchResource_"]],
  create_research_resource: ["POST","/api/v1/projects/{project_id}/resources",201,["ref","ResourceCreated"]],
  edit_research_resource: ["PATCH","/api/v1/projects/{project_id}/resources/{resource_id}",200,["ref","ResourceEdited"]],
  list_project_skills: ["GET","/api/v1/projects/{project_id}/skills",200,["ref","Page_ProjectSkill_"]],
  get_project_success: ["GET","/api/v1/projects/{project_id}/success",200,["ref","Success"]],
  list_project_tasks: ["GET","/api/v1/projects/{project_id}/tasks",200,["ref","Page_Task_"]],
  list_project_workload: ["GET","/api/v1/projects/{project_id}/workload",200,["ref","Page_Workload_"]],
  list_skills: ["GET","/api/v1/skills",200,["ref","Page_Skill_"]],
  list_masked_students: ["GET","/api/v1/students/masked",200,["ref","Page_MaskedProfile_"]],
  get_task: ["GET","/api/v1/tasks/{task_id}",200,["ref","Task"]],
  update_task_status: ["PATCH","/api/v1/tasks/{task_id}/status",200,["ref","AppliedStatus"]],
  grant_recommendation_consent: ["POST","/api/v1/team-builder/consent",200,["ref","ConsentResult"]],
  update_recommendation_preferences: ["PATCH","/api/v1/team-builder/preferences",200,["ref","Profile"]],
  get_recommendation_profile: ["GET","/api/v1/team-builder/profile",200,["ref","Profile"]],
  withdraw_recommendation_consent: ["POST","/api/v1/team-builder/withdrawal",200,["ref","ConsentResult"]],
} as const

export const schemas = {
  AccessTokenResponse: ["object",[["access_token",true,["string"]],["expires_in",true,["integer"]],["token_type",false,["enum",["bearer"]]]]],
  Account: ["object",[["created_at",true,["string"]],["display_name",true,["string"]],["id",true,["string"]],["is_active",true,["boolean"]],["roles",true,["array",["enum",["admin","student","advisor","coordinator","evaluator","auditor"]]]]]],
  AccountStatus: ["object",[["expected_active",true,["boolean"]],["is_active",true,["boolean"]]]],
  AddMember: ["object",[["candidate_id",true,["string"]]]],
  AdminSummary: ["object",[["accounts",true,["integer"]],["active_accounts",true,["integer"]],["active_admins",true,["integer"]],["role_counts",true,["array",["ref","RoleCount"]]]]],
  AnalyticsCurrency: ["object",[["allocated_amount",true,["string"]],["approved_amount",true,["string"]],["currency",true,["string"]],["pending_amount",true,["string"]],["project_count",true,["integer"]],["remaining_amount",true,["string"]]]],
  AnalyticsProject: ["object",[["accepted_count",true,["union",[["integer"],["null"]]]],["allocated_amount",true,["union",[["string"],["null"]]]],["application_count",true,["union",[["integer"],["null"]]]],["approved_amount",true,["union",[["string"],["null"]]]],["currency",true,["union",[["string"],["null"]]]],["done_count",true,["union",[["integer"],["null"]]]],["eligible_count",true,["union",[["integer"],["null"]]]],["id",true,["string"]],["pending_amount",true,["union",[["string"],["null"]]]],["progress_pct",true,["union",[["string"],["null"]]]],["published_avg_score",true,["union",[["string"],["null"]]]],["remaining_amount",true,["union",[["string"],["null"]]]],["status",true,["enum",["planning","active","completed","archived"]]],["title",true,["string"]],["utilization_pct",true,["union",[["string"],["null"]]]]]],
  AnalyticsSummary: ["object",[["acceptance_pct",true,["union",[["string"],["null"]]]],["accepted_count",true,["integer"]],["application_count",true,["integer"]],["done_count",true,["integer"]],["eligible_count",true,["integer"]],["finance_by_currency",true,["array",["ref","AnalyticsCurrency"]]],["finance_project_count",true,["integer"]],["progress_pct",true,["union",[["string"],["null"]]]],["progress_project_count",true,["integer"]],["project_count",true,["integer"]],["projects_by_status",true,["dictionary",["planning","active","completed","archived"],["integer"]]],["success_project_count",true,["integer"]]]],
  Application: ["object",[["id",true,["string"]],["opportunity_id",true,["string"]],["project_id",true,["string"]],["status",true,["enum",["submitted","under_review","accepted","rejected","withdrawn"]]],["submitted_at",true,["string"]]]],
  ApplicationSubmitted: ["object",[["application_id",true,["string"]]]],
  AppliedStatus: ["object",[["applied_status",true,["enum",["todo","in_progress","review","done","cancelled","archived"]]]]],
  AssignedMentorProject: ["object",[["project_id",true,["string"]],["status",true,["enum",["planning","active","completed","archived"]]],["title",true,["string"]]]],
  AuditEvent: ["object",[["action",true,["enum",["project_created","application_submitted","member_added","task_status_changed","expense_approved","user_role_assigned","user_role_revoked","user_account_status_changed","password_changed"]]],["actor_id",true,["string"]],["entity_id",true,["string"]],["entity_type",true,["enum",["project","application","task","expense","user"]]],["id",true,["string"]],["occurred_at",true,["string"]]]],
  BenchCase: ["object",[["baseline_ms",true,["number"]],["configuration",true,["enum",["baseline","optimized","application","audit_brin","audit_btree","expense","kanban","member","membership","mentor","opportunity","page","skill"]]],["description",true,["string"]],["distribution",true,["enum",["balanced","skewed"]]],["environment",true,["enum",["cloud","windows"]]],["equivalent",true,["boolean"]],["indexes",true,["array",["ref","BenchIndex"]]],["iqr_ms",true,["number"]],["max_ms",true,["number"]],["median_ms",true,["number"]],["min_ms",true,["number"]],["planning_ms",true,["number"]],["reduction_percent",true,["union",[["number"],["null"]]]],["scale",true,["enum",["small","medium","large"]]],["scenario_key",true,["string"]],["shared_hit",true,["union",[["number"],["null"]]]],["shared_read",true,["union",[["number"],["null"]]]],["speedup",true,["union",[["number"],["null"]]]],["workload",true,["enum",["Q01","Q01K","Q01R","Q02","Q03","Q04","Q04R","Q05","Q06","Q07","Q08","Q09","Q10","Q11"]]]]],
  BenchEnvironment: ["object",[["candidates",true,["integer"]],["datasets",true,["integer"]],["environment",true,["enum",["cloud","windows"]]],["postgres",true,["string"]],["read_blocks",true,["integer"]],["repetitions",true,["integer"]],["retained",true,["integer"]],["source_sha256",true,["string"]],["warmups",true,["integer"]],["workloads",true,["integer"]],["write_blocks",true,["integer"]]]],
  BenchIndex: ["object",[["build_ms",true,["number"]],["bytes",true,["integer"]],["name",true,["string"]],["relation",true,["string"]]]],
  BenchPage: ["object",[["experiment",true,["ref","BenchEnvironment"]],["items",true,["array",["ref","BenchCase"]]],["next_offset",true,["union",[["integer"],["null"]]]],["source",false,["enum",["archived_benchmark"]]]]],
  BenchPlan: ["object",[["case",true,["ref","BenchCase"]],["root",true,["ref","PlanNode"]],["source",false,["enum",["archived_benchmark"]]]]],
  Budget: ["object",[["allocated_amount",true,["string"]],["approved_amount",true,["string"]],["currency",true,["string"]],["pending_amount",true,["string"]],["project_id",true,["string"]],["remaining_amount",true,["string"]],["utilization_pct",true,["string"]]]],
  Candidate: ["object",[["display_name",true,["string"]],["explanation",true,["ref","Explanation"]],["total_score",true,["string"]],["user_id",true,["string"]]]],
  CatalogColumn: ["object",[["data_type",true,["string"]],["foreign_key",true,["boolean"]],["name",true,["string"]],["nullable",true,["boolean"]],["primary_key",true,["boolean"]],["unique_single",true,["boolean"]]]],
  CatalogConstraint: ["object",[["columns",true,["array",["string"]]],["deferrable",true,["boolean"]],["initially_deferred",true,["boolean"]],["kind",true,["enum",["PRIMARY KEY","FOREIGN KEY","UNIQUE","NOT NULL","CHECK","CONSTRAINT TRIGGER"]]],["name",true,["string"]],["schema_name",false,["enum",["public"]]],["table_name",true,["string"]],["target_columns",true,["array",["string"]]],["target_schema",true,["union",[["enum",["public"]],["null"]]]],["target_table",true,["union",[["string"],["null"]]]]]],
  CatalogIndex: ["object",[["bytes",true,["union",[["integer"],["null"]]]],["columns",true,["array",["union",[["string"],["null"]]]]],["method",true,["string"]],["name",true,["string"]],["partial",true,["boolean"]],["primary",true,["boolean"]],["ready",true,["boolean"]],["rh011_retained",true,["boolean"]],["schema_name",false,["enum",["public"]]],["table_name",true,["string"]],["unique",true,["boolean"]],["valid",true,["boolean"]]]],
  CatalogObject: ["object",[["criterion",true,["string"]],["description",true,["string"]],["kind",true,["enum",["procedure","view","function"]]],["module",true,["string"]],["name",true,["string"]],["parameters",true,["array",["ref","CatalogParameter"]]],["return_type",true,["union",[["string"],["null"]]]],["schema_name",false,["enum",["public"]]],["security_definer",true,["union",[["boolean"],["null"]]]]]],
  CatalogOverview: ["object",[["at_head",true,["boolean"]],["checks",true,["integer"]],["constraint_triggers",true,["integer"]],["expected_head",true,["string"]],["force_rls_tables",true,["integer"]],["foreign_keys",true,["integer"]],["functions",true,["integer"]],["indexes",true,["integer"]],["not_null",true,["integer"]],["partial_unique_indexes",true,["integer"]],["postgres",true,["string"]],["primary_keys",true,["integer"]],["procedures",true,["integer"]],["revision",true,["string"]],["rls_tables",true,["integer"]],["source",false,["enum",["live_catalog"]]],["tables",true,["integer"]],["unique_constraints",true,["integer"]],["views",true,["integer"]]]],
  CatalogParameter: ["object",[["data_type",true,["string"]],["mode",true,["string"]]]],
  CatalogPolicy: ["object",[["command",true,["enum",["SELECT","INSERT","UPDATE","DELETE","ALL"]]],["name",true,["string"]],["table_name",true,["string"]]]],
  CatalogRole: ["object",[["bypass_rls",true,["boolean"]],["login",true,["boolean"]],["name",true,["string"]]]],
  CatalogSecurity: ["object",[["policies",true,["array",["ref","CatalogPolicy"]]],["roles",true,["array",["ref","CatalogRole"]]]]],
  CatalogSnapshot: ["object",[["constraints",true,["array",["ref","CatalogConstraint"]]],["indexes",true,["array",["ref","CatalogIndex"]]],["objects",true,["array",["ref","CatalogObject"]]],["overview",true,["ref","CatalogOverview"]],["security",true,["ref","CatalogSecurity"]],["tables",true,["array",["ref","CatalogTable"]]]]],
  CatalogTable: ["object",[["columns",true,["array",["ref","CatalogColumn"]]],["description",true,["string"]],["force_rls",true,["boolean"]],["name",true,["string"]],["rls",true,["boolean"]],["schema_name",false,["enum",["public"]]]]],
  ChangeResult: ["object",[["changed",false,["enum",[true]]]]],
  CompletedMentorFeedback: ["object",[["feedback",true,["union",[["string"],["null"]]]],["scheduled_at",true,["string"]],["session_id",true,["string"]]]],
  Consent: ["object",[["version",true,["integer"]]]],
  ConsentResult: ["object",[["changed",true,["boolean"]],["profile",true,["ref","Profile"]]]],
  CreateProject: ["object",[["independent_team_limit",false,["union",[["integer"],["null"]]]],["opportunity_id",false,["union",[["string"],["null"]]]],["starts_at",true,["string"]],["summary",true,["string"]],["target_end_at",false,["union",[["string"],["null"]]]],["title",true,["string"]]]],
  Dashboard: ["object",[["budgets_by_currency",true,["array",["ref","DeskFinance"]]],["open_opportunity_count",true,["integer"]],["project_progress",true,["array",["ref","Progress"]]],["upcoming_tasks",true,["array",["ref","Task"]]],["visible_active_project_count",true,["integer"]],["visible_open_task_count",true,["integer"]],["visible_projects_by_status",true,["dictionary",["planning","active","completed","archived"],["integer"]]]]],
  DeskFinance: ["object",[["allocated_amount",true,["string"]],["approved_amount",true,["string"]],["currency",true,["string"]],["pending_amount",true,["string"]],["remaining_amount",true,["string"]]]],
  ErrorResponse: ["object",[["code",true,["string"]],["message",true,["string"]]]],
  ExpectedSessionVersion: ["object",[["expected_version",true,["string"]]]],
  Expense: ["object",[["amount",true,["string"]],["category",true,["string"]],["currency",true,["string"]],["decided_at",true,["union",[["string"],["null"]]]],["id",true,["string"]],["status",true,["enum",["pending","approved","rejected","cancelled"]]],["submitted_at",true,["string"]]]],
  ExpenseApproved: ["object",[["expense_status",true,["enum",["approved"]]],["remaining_amount",true,["string"]]]],
  Explanation: ["object",[["availability_score",true,["string"]],["coverage_score",true,["string"]],["covered_slots",true,["string"]],["experience_score",true,["string"]],["interest_score",true,["string"]],["matched_skills",true,["array",["ref","MatchedSkill"]]],["total_gap",true,["string"]]]],
  Identity: ["object",[["display_name",true,["string"]],["id",true,["integer"]],["is_active",true,["boolean"]],["roles",true,["array",["string"]]]]],
  Input: ["object",[]],
  LibraryPage: ["object",[["can_write",true,["boolean"]],["has_more",true,["boolean"]],["items",true,["array",["ref","VersionedResource"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Liveness: ["object",[["status",false,["enum",["alive"]]]]],
  ManagedMentorSession: ["object",[["advisor_id",true,["string"]],["feedback",true,["union",[["string"],["null"]]]],["id",true,["string"]],["project_id",true,["string"]],["scheduled_at",true,["string"]],["session_version",true,["string"]],["status",true,["enum",["scheduled","completed","cancelled"]]]]],
  MaskedProfile: ["object",[["display_name",true,["string"]],["masked_email",true,["union",[["string"],["null"]]]],["masked_phone",true,["union",[["string"],["null"]]]],["user_id",true,["string"]]]],
  MatchedSkill: ["object",[["gap",true,["integer"]],["skill_id",true,["string"]],["skill_label",true,["string"]]]],
  Member: ["object",[["display_name",true,["union",[["string"],["null"]]]],["joined_at",true,["string"]],["member_role",true,["enum",["leader","member"]]],["user_id",true,["string"]]]],
  MemberAdded: ["object",[["member_user_id",true,["string"]]]],
  MentorChanged: ["object",[["session_version",true,["string"]]]],
  MentorComplete: ["object",[["expected_version",true,["string"]],["feedback",false,["union",[["string"],["null"]]]]]],
  MentorReschedule: ["object",[["expected_version",true,["string"]],["scheduled_at",true,["string"]]]],
  MentorSchedule: ["object",[["scheduled_at",true,["string"]]]],
  MentorScheduled: ["object",[["session_id",true,["string"]],["session_version",true,["string"]]]],
  MentorSession: ["object",[["advisor_id",true,["string"]],["feedback",true,["union",[["string"],["null"]]]],["id",true,["string"]],["project_id",true,["string"]],["scheduled_at",true,["string"]],["status",true,["enum",["scheduled","completed","cancelled"]]]]],
  MentorWorkload: ["object",[["active_project_count",true,["integer"]],["advisor_id",true,["string"]],["upcoming_session_count",true,["integer"]]]],
  Milestone: ["object",[["due_at",true,["string"]],["id",true,["string"]],["status",true,["enum",["open","done","cancelled"]]],["title",true,["string"]]]],
  Opportunity: ["object",[["category",true,["string"]],["closes_at",true,["string"]],["eligibility_text",false,["union",[["string"],["null"]]]],["max_team_size",true,["integer"]],["opens_at",false,["union",[["string"],["null"]]]],["opportunity_id",true,["string"]],["organizer",true,["string"]],["status",false,["union",[["enum",["draft","open","closed"]],["null"]]]],["title",true,["string"]]]],
  Page_Account_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Account"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_AnalyticsProject_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","AnalyticsProject"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Application_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Application"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_AssignedMentorProject_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","AssignedMentorProject"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_AuditEvent_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","AuditEvent"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_CompletedMentorFeedback_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","CompletedMentorFeedback"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Expense_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Expense"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_ManagedMentorSession_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","ManagedMentorSession"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_MaskedProfile_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","MaskedProfile"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Member_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Member"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_MentorSession_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","MentorSession"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_MentorWorkload_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","MentorWorkload"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Milestone_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Milestone"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Opportunity_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Opportunity"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_ProjectSkill_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","ProjectSkill"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Project_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Project"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_ResearchResource_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","ResearchResource"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Skill_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Skill"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_StudentSkill_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","StudentSkill"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Task_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Task"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  Page_Workload_: ["object",[["has_more",true,["boolean"]],["items",true,["array",["ref","Workload"]]],["next_cursor",false,["union",[["string"],["null"]]]],["next_offset",false,["union",[["integer"],["null"]]]]]],
  PasswordChange: ["object",[["current_password",true,["string"]],["email",true,["string"]],["new_password",true,["string"]]]],
  PlanNode: ["object",[["actual_rows",false,["union",[["number"],["null"]]]],["children",true,["array",["ref","PlanNode"]]],["heap_fetches",false,["union",[["number"],["null"]]]],["index",false,["union",[["string"],["null"]]]],["loops",false,["union",[["number"],["null"]]]],["node_type",true,["string"]],["plan_rows",false,["union",[["number"],["null"]]]],["relation",false,["union",[["string"],["null"]]]],["shared_hit",false,["union",[["number"],["null"]]]],["shared_read",false,["union",[["number"],["null"]]]],["startup_cost",false,["union",[["number"],["null"]]]],["temp_read",false,["union",[["number"],["null"]]]],["temp_written",false,["union",[["number"],["null"]]]],["total_cost",false,["union",[["number"],["null"]]]]]],
  Preferences: ["object",[["availability_hours",true,["union",[["string"],["null"]]]],["experience_count",true,["union",[["integer"],["null"]]]],["interest_category",true,["union",[["string"],["null"]]]]]],
  Profile: ["object",[["availability_hours",true,["union",[["string"],["null"]]]],["consent_granted_at",true,["union",[["string"],["null"]]]],["consent_version",true,["union",[["integer"],["null"]]]],["consent_withdrawn_at",true,["union",[["string"],["null"]]]],["current_consent_version",true,["integer"]],["experience_count",true,["union",[["integer"],["null"]]]],["interest_category",true,["union",[["string"],["null"]]]],["participating",true,["boolean"]]]],
  Progress: ["object",[["done_count",true,["integer"]],["eligible_count",true,["integer"]],["progress_pct",true,["string"]],["project_id",true,["string"]]]],
  Project: ["object",[["created_at",true,["string"]],["id",true,["string"]],["opportunity_id",true,["union",[["string"],["null"]]]],["starts_at",true,["string"]],["status",true,["enum",["planning","active","completed","archived"]]],["summary",true,["string"]],["target_end_at",true,["union",[["string"],["null"]]]],["title",true,["string"]]]],
  ProjectCreated: ["object",[["project_id",true,["string"]]]],
  ProjectDetail: ["object",[["created_at",true,["string"]],["id",true,["string"]],["opportunity_id",true,["union",[["string"],["null"]]]],["progress_pct",true,["union",[["string"],["null"]]]],["published_avg_score",true,["union",[["string"],["null"]]]],["remaining_amount",true,["union",[["string"],["null"]]]],["starts_at",true,["string"]],["status",true,["enum",["planning","active","completed","archived"]]],["summary",true,["string"]],["target_end_at",true,["union",[["string"],["null"]]]],["title",true,["string"]]]],
  ProjectSkill: ["object",[["label",true,["string"]],["required_count",true,["integer"]],["required_level",true,["integer"]],["skill_id",true,["string"]]]],
  Readiness: ["object",[["status",true,["enum",["ready","unavailable"]]]]],
  RecommendationContext: ["object",[["active_members",true,["integer"]],["capacity",true,["integer"]],["project_id",true,["string"]],["remaining_capacity",true,["integer"]],["required_skills",true,["array",["ref","RequiredSkill"]]],["total_gap",true,["string"]]]],
  Recommendations: ["object",[["items",true,["array",["ref","Candidate"]]]]],
  RequiredSkill: ["object",[["gap",true,["integer"]],["qualified_active_members",true,["string"]],["required_members",true,["integer"]],["required_proficiency",true,["integer"]],["skill_id",true,["string"]],["skill_label",true,["string"]]]],
  ResearchResource: ["object",[["doi",true,["union",[["string"],["null"]]]],["id",true,["string"]],["notes",true,["union",[["string"],["null"]]]],["title",true,["string"]],["url",true,["union",[["string"],["null"]]]]]],
  ResourceCreate: ["object",[["doi",false,["union",[["string"],["null"]]]],["notes",false,["union",[["string"],["null"]]]],["title",true,["string"]],["url",false,["union",[["string"],["null"]]]]]],
  ResourceCreated: ["object",[["edit_version",true,["string"]],["resource_id",true,["string"]]]],
  ResourceEdit: ["object",[["expected_version",true,["string"]],["notes",false,["union",[["string"],["null"]]]],["title",true,["string"]],["url",false,["union",[["string"],["null"]]]]]],
  ResourceEdited: ["object",[["edit_version",true,["string"]]]],
  Role: ["object",[["code",true,["enum",["admin","student","advisor","coordinator","evaluator","auditor"]]],["id",true,["string"]]]],
  RoleChange: ["object",[["assigned",true,["boolean"]],["role",true,["enum",["admin","student","advisor","coordinator","evaluator","auditor"]]]]],
  RoleCount: ["object",[["accounts",true,["integer"]],["role",true,["enum",["admin","student","advisor","coordinator","evaluator","auditor"]]]]],
  Skill: ["object",[["code",true,["string"]],["id",true,["string"]],["label",true,["string"]]]],
  StudentSkill: ["object",[["proficiency",true,["integer"]],["skill_id",true,["string"]],["skill_label",true,["string"]]]],
  Success: ["object",[["accepted_count",true,["integer"]],["application_count",true,["integer"]],["project_id",true,["string"]],["published_avg_score",true,["union",[["string"],["null"]]]]]],
  Task: ["object",[["assignee_id",true,["union",[["string"],["null"]]]],["completed_at",true,["union",[["string"],["null"]]]],["due_at",true,["union",[["string"],["null"]]]],["id",true,["string"]],["milestone_id",true,["union",[["string"],["null"]]]],["priority",true,["enum",["low","normal","high"]]],["project_id",true,["string"]],["status",true,["enum",["todo","in_progress","review","done","cancelled","archived"]]],["title",true,["string"]],["updated_at",true,["string"]]]],
  UpdateStatus: ["object",[["expected_status",true,["enum",["todo","in_progress","review","done","cancelled","archived"]]],["new_status",true,["enum",["todo","in_progress","review","done","cancelled","archived"]]]]],
  VersionedResource: ["object",[["doi",true,["union",[["string"],["null"]]]],["edit_version",true,["string"]],["id",true,["string"]],["notes",true,["union",[["string"],["null"]]]],["title",true,["string"]],["url",true,["union",[["string"],["null"]]]]]],
  Workload: ["object",[["done_count",true,["integer"]],["open_count",true,["integer"]],["project_id",true,["string"]],["user_id",true,["string"]]]],
} as const
