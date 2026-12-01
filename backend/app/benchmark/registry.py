"""Versioned SQL allowlist. Selection never accepts SQL or identifiers from the CLI."""

from dataclasses import dataclass
from datetime import timedelta

import sqlalchemy as sa

VERSION = 1


@dataclass(frozen=True)
class Candidate:
    name: str
    table: str
    suffix: str

    @property
    def ddl(self):
        return f"CREATE INDEX {self.name} ON public.{self.table} {self.suffix}"


CANDIDATES = {
    "page": Candidate("ix_rh011_tasks_project_updated", "tasks", "(project_id, updated_at DESC, id DESC)"),
    "member": Candidate("ix_rh011_tasks_member_state", "tasks", "(project_id, assignee_id, status)"),
    "opportunity": Candidate("ix_rh011_opportunity_window", "opportunities", "(status, closes_at, id)"),
    "expense": Candidate("ix_rh011_expense_budget_state", "expenses", "(budget_id, status)"),
    "membership": Candidate("ix_rh011_active_membership", "project_members", "(user_id, project_id) WHERE ended_at IS NULL"),
    "kanban": Candidate("ix_rh011_tasks_kanban", "tasks", "(project_id, status, due_at, id)"),
    "application": Candidate("ix_rh011_application_call_state", "applications", "(opportunity_id, status, id)"),
    "mentor": Candidate("ix_rh011_mentor_schedule", "mentor_sessions", "(advisor_id, status, scheduled_at, id)"),
    "audit_btree": Candidate("ix_rh011_audit_clock_id", "audit_logs", "(occurred_at DESC, id DESC)"),
    "audit_brin": Candidate("ix_rh011_audit_clock_brin", "audit_logs", "USING brin (occurred_at) WITH (pages_per_range=16)"),
    "skill": Candidate("ix_rh011_skill_proficiency", "user_skills", "(skill_id, proficiency, user_id)"),
}


@dataclass(frozen=True)
class Workload:
    description: str
    module: str
    sql: str
    actor_key: str
    candidates: tuple[str, ...] = ()
    ordered: bool = True
    role: str = "rh_app"
    privacy: str = "synthetic scoped business rows"


PAGE = """
    SELECT t.id, t.status, t.updated_at FROM public.tasks AS t
    WHERE t.project_id = :project
"""
ORDERED_PAGE = " ORDER BY t.updated_at DESC, t.id DESC LIMIT 25"
OWNER_SCOPE = """
    AND EXISTS (
        SELECT FROM public.project_members m JOIN public.users u ON u.id=m.user_id
        WHERE m.project_id=t.project_id AND m.user_id=:leader AND m.member_role='leader'
          AND m.ended_at IS NULL AND u.is_active
    )
"""
EXPENSE = """
    SELECT sum(e.amount) AS approved FROM public.expenses e
    WHERE e.budget_id = :budget AND e.status='approved'
"""
FINANCE_SCOPE = """
    AND EXISTS (
        SELECT FROM public.budgets b JOIN public.projects p ON p.id=b.project_id
        JOIN public.opportunities o ON o.id=p.opportunity_id
        JOIN public.users u ON u.id=o.coordinator_id
        JOIN public.user_roles ur ON ur.user_id=u.id JOIN public.roles r ON r.id=ur.role_id
        WHERE b.id=e.budget_id AND u.id=:finance AND r.code='coordinator' AND u.is_active
    )
"""

WORKLOADS = {
    "Q01": Workload("İlk görev sayfası", "Görevler", PAGE + ORDERED_PAGE, "leader", ("page",)),
    "Q01K": Workload("Devam anahtarlı görev sayfası", "Görevler", PAGE + """
        AND (t.updated_at, t.id) < (:page_at, :page_id)
    """ + ORDERED_PAGE, "leader", ("page",)),
    "Q02": Workload("Atanan üye iş yükü", "Görevler", """
        SELECT count(*) FILTER (WHERE status IN ('todo','in_progress','review')) AS open_count,
               count(*) FILTER (WHERE status='done') AS done_count
        FROM public.tasks WHERE project_id=:project AND assignee_id=:member
          AND status IN ('todo','in_progress','review','done')
    """, "member", ("member",), False),
    "Q03": Workload("Kategori ve sabit kabul penceresi", "Fırsatlar", """
        SELECT id, category, closes_at FROM public.opportunities
        WHERE status='open' AND opens_at<=:as_of AND closes_at>:as_of AND category=:category
        ORDER BY closes_at, id LIMIT 25
    """, "coordinator", ("opportunity",)),
    "Q04": Workload("Tek bütçede onaylanan gider toplamı", "Finans", EXPENSE, "finance", ("expense",), False),
    "Q05": Workload("Aktif üyelikler", "Projeler", """
        SELECT project_id, user_id FROM public.project_members
        WHERE user_id=:leader AND ended_at IS NULL ORDER BY project_id
    """, "leader", ("membership",)),
    "Q06": Workload("Kanban durumu ve son tarih sırası", "Görevler", """
        SELECT id, due_at FROM public.tasks WHERE project_id=:project AND status='todo' AND due_at>=:due_floor
        ORDER BY due_at,id LIMIT 25
    """, "leader", ("kanban",)),
    "Q07": Workload("Fırsatın durum filtreli başvuruları", "Başvurular", """
        SELECT id, status FROM public.applications WHERE opportunity_id=:opportunity AND status='accepted'
        ORDER BY id
    """, "finance", ("application",)),
    "Q08": Workload("Aktif danışmanın planlanmış görüşmeleri", "Mentorluk", """
        SELECT id, scheduled_at FROM public.mentor_sessions
        WHERE advisor_id=:advisor AND status='scheduled' ORDER BY scheduled_at,id LIMIT 25
    """, "advisor", ("mentor",)),
    "Q09": Workload("Yönetici audit zaman aralığı", "Yönetim", """
        SELECT id, action, entity_type, occurred_at FROM public.v_audit_events
        WHERE occurred_at>=:audit_start AND (occurred_at,id)<(:audit_end,:audit_id)
        ORDER BY occurred_at DESC,id DESC LIMIT 25
    """, "admin", ("audit_btree","audit_brin"), privacy="synthetic audit metadata"),
    "Q10": Workload("Öz beceri filtresi", "Profil", """
        SELECT skill_id, proficiency FROM public.v_student_skills
        WHERE user_id=:learner AND skill_id=:skill AND proficiency>=1 ORDER BY skill_id
    """, "learner", ("skill",)),
    "Q11": Workload("Yayımlanmış değerlendirme ortalaması", "Başvurular", """
        SELECT published_avg_score FROM public.v_project_success_stats WHERE project_id=2
    """, "fanout_leader", ordered=False),
    "Q01R": Workload("Yönetimce yeniden kurulan aktif lider kapsamı", "Görevler",
                    PAGE + OWNER_SCOPE + ORDERED_PAGE, "leader", role="administrative_reference"),
    "Q04R": Workload("Yönetimce yeniden kurulan koordinatör kapsamı", "Finans",
                    EXPENSE + FINANCE_SCOPE, "finance", ordered=False, role="administrative_reference"),
}


def parameters(db, reference):
    """Resolve fixture IDs deterministically in this fresh dataset."""
    def one(sql):
        return db.exec_driver_sql(sql).one()

    project, leader, due_floor = one("SELECT id, created_by, starts_at FROM public.projects WHERE id=3")
    member, = one("""
        SELECT user_id FROM public.project_members
        WHERE project_id=3 AND member_role='member' AND ended_at IS NULL ORDER BY user_id LIMIT 1
    """)
    page_at, page_id = one("""
        SELECT updated_at,id FROM public.tasks WHERE project_id=3 ORDER BY updated_at DESC,id DESC OFFSET 24 LIMIT 1
    """)
    budget, opportunity, finance, fanout_leader = one("""
        SELECT b.id,o.id,o.coordinator_id,p.created_by FROM public.budgets b
        JOIN public.projects p ON p.id=b.project_id JOIN public.opportunities o ON o.id=p.opportunity_id
        WHERE p.id=2
    """)
    coordinator, category = one("SELECT coordinator_id,category FROM public.opportunities WHERE status='open' ORDER BY id LIMIT 1")
    advisor, = one("SELECT advisor_id FROM public.mentor_sessions WHERE status='scheduled' ORDER BY id LIMIT 1")
    learner, skill = one("SELECT user_id,skill_id FROM public.user_skills ORDER BY user_id,skill_id LIMIT 1")
    admin, = one("""SELECT min(ur.user_id) FROM public.user_roles ur JOIN public.roles r ON r.id=ur.role_id WHERE r.code='admin'""")
    audit_end, audit_id = one("SELECT occurred_at,id FROM public.audit_logs ORDER BY occurred_at DESC,id DESC OFFSET 2 LIMIT 1")
    audit_start, = one("SELECT percentile_disc(0.80) WITHIN GROUP (ORDER BY occurred_at) FROM public.audit_logs")
    return dict(project=project, leader=leader, member=member, due_floor=due_floor, page_at=page_at, page_id=page_id,
                budget=budget, opportunity=opportunity, finance=finance, fanout_leader=fanout_leader,
                coordinator=coordinator, category=category, as_of=reference+timedelta(hours=1),
                advisor=advisor, learner=learner, skill=skill, admin=admin, audit_end=audit_end,
                audit_id=audit_id, audit_start=audit_start)


def statement(workload):
    return sa.text(workload.sql)
