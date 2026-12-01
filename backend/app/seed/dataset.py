"""Pure deterministic generation of fictional ResearchHub records."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import cycle
from random import Random
from typing import Any

from app.seed import catalog

GENERATOR_VERSION = "1"
DEFAULT_REFERENCE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
LOAD_WINDOW = timedelta(days=1825)
PASSWORD_PLACEHOLDER = "!RH005-SYNTHETIC-NON-AUTHENTICATING!"

# Every mapped table is represented, including deliberately empty tables.
TABLES = (
    "roles", "users", "user_roles", "skills", "user_skills", "opportunities",
    "projects", "project_members", "project_skills", "project_advisors",
    "milestones", "tasks", "research_resources", "mentor_sessions", "budgets",
    "expenses", "applications", "application_evaluations", "audit_logs",
    "recommendation_profiles",
)

Row = dict[str, Any]


@dataclass(frozen=True)
class Change:
    table: str
    id: int
    values: Row


@dataclass
class Dataset:
    profile: str
    seed: int
    reference_time: datetime
    scale: int
    rows: dict[str, list[Row]] = field(default_factory=lambda: {table: [] for table in TABLES})
    changes: list[Change] = field(default_factory=list)
    fixtures: dict[str, Row] = field(default_factory=dict)

    @property
    def opens_at(self) -> datetime:
        return self.reference_time

    @property
    def closes_at(self) -> datetime:
        return self.reference_time + LOAD_WINDOW

    def final_rows(self) -> dict[str, list[Row]]:
        final = {table: [row.copy() for row in rows] for table, rows in self.rows.items()}
        for change in self.changes:
            final[change.table][change.id - 1].update(change.values)
        return final


@dataclass(frozen=True)
class Shape:
    users_by_role: tuple[int, ...]
    skills: int
    user_skills: int
    opportunities: int
    projects: int
    members: int
    project_skills: int
    advisors: int
    milestones: int
    tasks: int
    resources: int
    sessions: int
    budgets: int
    expenses: int
    applications: int
    evaluations: int


SMOKE = Shape(
    users_by_role=(12, 4, 3, 3, 1, 1), skills=24, user_skills=45, opportunities=8,
    projects=12, members=36, project_skills=36, advisors=9, milestones=24, tasks=48,
    resources=30, sessions=15, budgets=9, expenses=36, applications=5, evaluations=8,
)
DEMO = Shape(
    users_by_role=(250, 35, 15, 6, 2, 2), skills=60, user_skills=1250, opportunities=40,
    projects=100, members=350, project_skills=300, advisors=80, milestones=250, tasks=1000,
    resources=300, sessions=180, budgets=80, expenses=500, applications=60, evaluations=100,
)


def distribution(total: int, ids: list[int]) -> dict[int, int]:
    per_id, extra = divmod(total, len(ids))
    return {key: per_id + (i < extra) for i, key in enumerate(ids)}


class DatasetBuilder:
    def __init__(self, dataset: Dataset, shape: Shape):
        self.dataset = dataset
        self.shape = shape
        self.rng = Random(dataset.seed)
        self.reference = dataset.reference_time
        self.rows = dataset.rows

    def add(self, table: str, **values: Any) -> Row:
        row = dict(id=len(self.rows[table]) + 1, **values)
        self.rows[table].append(row)
        return row

    def change(self, table: str, row: Row, **values: Any) -> None:
        self.dataset.changes.append(Change(table, row["id"], values))

    def identity(self) -> dict[str, list[int]]:
        users: dict[str, list[int]] = {}
        roles: dict[str, int] = {}
        for role, count in zip(catalog.ROLE_CODES, self.shape.users_by_role, strict=True):
            roles[role] = self.add("roles", code=role)["id"]
            users[role] = []
            for n in range(1, count + 1):
                first = self.rng.choice(catalog.FIRST_NAMES)
                last = self.rng.choice(catalog.LAST_NAMES)
                user = self.add(
                    "users", email=f"seed-{role}-{n:04d}@researchhub.example", phone=None,
                    display_name=f"{first} {last} (Kurgu)", password_hash=PASSWORD_PLACEHOLDER,
                    is_active=True, created_at=self.reference - timedelta(days=self.rng.randint(200, 540)),
                )
                users[role].append(user["id"])
                self.rows["user_roles"].append({"user_id": user["id"], "role_id": roles[role]})
        for source, extra_role in (
            ("coordinator", "admin"), ("advisor", "evaluator"), ("evaluator", "auditor")
        ):
            self.rows["user_roles"].append({"user_id": users[source][0], "role_id": roles[extra_role]})
        for code, label in catalog.SKILLS[:self.shape.skills]:
            self.add("skills", code=code, label=label)
        students = users["student"]
        for student, count in distribution(self.shape.user_skills, students[:-1]).items():
            for skill in sorted(self.rng.sample(range(1, self.shape.skills + 1), count)):
                self.rows["user_skills"].append({
                    "user_id": student, "skill_id": skill, "proficiency": self.rng.randint(1, 5)
                })
        return users

    def projects(self, users: dict[str, list[int]]) -> tuple[list[Row], dict[int, list[int]], list[Row]]:
        opportunities = []
        closed_opportunities = []
        for i in range(1, self.shape.opportunities + 1):
            category = catalog.OPPORTUNITY_CATEGORIES[(i - 1) % len(catalog.OPPORTUNITY_CATEGORIES)]
            opportunity = self.add(
                "opportunities", coordinator_id=users["coordinator"][(i - 1) % len(users["coordinator"])],
                title=f"[Kurgu] {category} — Araştırma çağrısı {i:03d}",
                organizer="ResearchHub Kurgu Araştırma Programı", category=category,
                eligibility_text="Kurgu çağrı. Sentetik öğrenci ekipleri için sunum verisi.",
                opens_at=self.dataset.opens_at, closes_at=self.dataset.closes_at,
                status="draft" if i == self.shape.opportunities else "open",
                max_team_size={1: 3, 2: 5}.get(i, self.rng.randint(3, 5)),
            )
            opportunities.append(opportunity)
            if i % 3 == 0 and opportunity["status"] == "open":
                closed_opportunities.append(opportunity)

        projects = []
        team: dict[int, list[int]] = {}
        students = users["student"][:-1]  # Keep the last student available for future add-member calls.
        tail_ids = list(range(4, self.shape.projects + 1))
        member_counts = {1: 1, 2: 4, 3: 3} | distribution(self.shape.members - 8, tail_ids)
        skill_counts = distribution(self.shape.project_skills, list(range(1, self.shape.projects + 1)))
        for i in range(1, self.shape.projects + 1):
            subject, title = catalog.TOPICS[(i - 1) % len(catalog.TOPICS)]
            leader_index = (i - 1) % len(students)
            leader = students[leader_index]
            if i in (1, 5, 6) or (i > 6 and i % 5 == 0):
                opportunity = None
            else:
                opportunity = opportunities[(i - 2) % (len(opportunities) - 1)]
            start = self.reference - timedelta(days=self.rng.randint(90, 150))
            project = self.add(
                "projects", opportunity_id=None if opportunity is None else opportunity["id"],
                created_by=leader, title=f"{title} — Kurgu Proje {i:03d}",
                summary=f"{subject} alanında sentetik veriyle yöntem karşılaştırması ve sonuçların raporlanması.",
                starts_at=start, target_end_at=self.reference + timedelta(days=self.rng.randint(30, 100)),
                status="planning" if i == 1 or i % 7 == 0 else "active",
                independent_team_limit=4 if opportunity is None else None,
                created_at=start - timedelta(days=10),
            )
            projects.append(project)
            capacity = 4 if opportunity is None else opportunity["max_team_size"]
            count = member_counts[i]
            historical = i == 2 or (i > 3 and i % 3 == 0 and count > 2)
            active_count = min(capacity, count - historical)
            # Sample positions around the leader without copying the whole
            # student pool for every project in a scaled profile.
            positions = self.rng.sample(range(len(students) - 1), count - 1)
            people = [leader, *(students[n + (n >= leader_index)] for n in positions)]
            team[i] = people[:active_count]
            for position, member in enumerate(people):
                self.rows["project_members"].append({
                    "project_id": i, "user_id": member,
                    "member_role": "leader" if position == 0 else "member",
                    "joined_at": start, "ended_at": None if position < active_count else start + timedelta(days=14),
                })
            for skill in sorted(self.rng.sample(range(1, self.shape.skills + 1), skill_counts[i])):
                self.rows["project_skills"].append({
                    "project_id": i, "skill_id": skill, "required_level": self.rng.randint(1, 5),
                    "required_count": self.rng.randint(1, capacity),
                })
        return projects, team, closed_opportunities

    def work(self, projects: list[Row], team: dict[int, list[int]], users: dict[str, list[int]]) -> None:
        remaining_ids = [p["id"] for p in projects[2:]]
        milestone_counts = {2: 3} | distribution(self.shape.milestones - 3, remaining_ids)
        task_counts = {2: 6} | distribution(self.shape.tasks - 6, remaining_ids)
        resource_counts = {2: 3} | distribution(
            self.shape.resources - 3, [key for key in remaining_ids if key % 4 != 0]
        )
        task_states = ("todo", "in_progress", "review", "done", "cancelled", "archived")
        for project in projects[1:]:
            key = project["id"]
            subject = catalog.TOPICS[(key - 1) % len(catalog.TOPICS)][0]
            milestones = []
            for n in range(milestone_counts[key]):
                milestone = self.add(
                    "milestones", project_id=key,
                    title=f"{subject} · {catalog.MILESTONE_TITLES[n % len(catalog.MILESTONE_TITLES)]}",
                    due_at=project["starts_at"] + timedelta(days=30 + 7 * n), status="open",
                )
                milestones.append(milestone["id"])
                if n % 3 != 0:
                    self.change("milestones", milestone, status=("done" if n % 3 == 1 else "cancelled"))
            for n in range(task_counts[key]):
                due = project["starts_at"] + timedelta(days=20 + 3 * n)
                task = self.add(
                    "tasks", project_id=key, milestone_id=None if n % 4 == 3 else milestones[n % len(milestones)],
                    assignee_id=None if n % 4 == 2 else team[key][n % len(team[key])],
                    title=f"{subject} · {catalog.TASK_TITLES[n % len(catalog.TASK_TITLES)]} ({n + 1:02d})",
                    priority=("low", "normal", "high")[n % 3], status="todo",
                    due_at=None if n % 5 == 4 else due, completed_at=None,
                    updated_at=project["starts_at"],
                )
                final_state = task_states[(n if key == 2 else n + key) % len(task_states)]
                if final_state in ("done", "archived"):
                    self.change("tasks", task, status="done", completed_at=due - timedelta(days=1), updated_at=due)
                if final_state not in ("todo", "done"):
                    self.change("tasks", task, status=final_state, updated_at=due + timedelta(days=1))
                if key == 2 and n == 0:
                    self.dataset.fixtures["task_update"] = {"task_id": task["id"], "status": "todo"}
                if key == 2 and n == 5:
                    self.dataset.fixtures["archived_task"] = {
                        "task_id": task["id"], "status": "archived", "has_completed_at": True,
                    }
            for n in range(1, resource_counts.get(key, 0) + 1):
                self.add(
                    "research_resources", project_id=key, title=f"Kurgu {catalog.RESOURCE_TITLES[(n - 1) % len(catalog.RESOURCE_TITLES)]} · {subject}",
                    doi=None if n <= 2 else f"10.0000/researchhub-{n}",
                    url=f"https://researchhub.example/resources/{key}-{n}",
                    notes="Sentetik akademik kaynak örneği.", created_by=project["created_by"],
                )

        assigned_projects = projects[1:self.shape.advisors]
        session_counts = {2: 2} | distribution(
            self.shape.sessions - 2, [project["id"] for project in assigned_projects[1:]]
        )
        advisors = users["advisor"]
        for project in assigned_projects:
            key = project["id"]
            advisor = advisors[(key - 2) % (len(advisors) - 1)]
            self.rows["project_advisors"].append({
                "project_id": key, "advisor_id": advisor, "assigned_at": project["starts_at"], "ended_at": None,
            })
            for n in range(session_counts[key]):
                status = ("scheduled", "completed", "cancelled")[(n if key == 2 else n + key) % 3]
                offset = timedelta(days=5 if status == "scheduled" else -3 - n)
                session = self.add(
                    "mentor_sessions", project_id=key, advisor_id=advisor, status="scheduled",
                    scheduled_at=self.reference + offset, feedback=None,
                )
                if status == "completed":
                    self.change("mentor_sessions", session, status=status, feedback="Kurgu not: yöntem karşılaştırıldı.")
                elif status == "cancelled":
                    self.change("mentor_sessions", session, status=status)
        self.rows["project_advisors"].append({
            "project_id": 2, "advisor_id": advisors[-1], "assigned_at": projects[1]["starts_at"],
            "ended_at": projects[1]["starts_at"] + timedelta(days=28),
        })

    def finances(self, projects: list[Row], users: dict[str, list[int]], opportunities: list[Row]) -> None:
        budget_projects = projects[1:self.shape.budgets + 1]
        expense_counts = {2: 5, 6: 0} | distribution(
            self.shape.expenses - 5, [p["id"] for p in budget_projects if p["id"] not in (2, 6)]
        )
        statuses = ("approved", "pending", "rejected", "cancelled", "approved_then_cancelled")
        for project in budget_projects:
            key = project["id"]
            categories = cycle(catalog.EXPENSE_CATEGORIES)
            if key == 2:
                items = [
                    ("approved", Decimal("35.50")), ("approved", Decimal("22.25")),
                    ("pending", Decimal("20.00")), ("pending", Decimal("60.00")),
                    ("approved_then_cancelled", Decimal("15.55")),
                ]
                allocated = Decimal("100.00")
            else:
                items = [
                    ("pending" if key == 5 else statuses[n % len(statuses)],
                     Decimal(self.rng.randint(1000, 8500)) / Decimal(100))
                    for n in range(expense_counts[key])
                ]
                approved = sum((amount for status, amount in items if status == "approved"), Decimal(0))
                if key == 5:
                    allocated = Decimal("0.00")
                elif key == 7:
                    # An exactly consumed budget needs no temporary historical approvals.
                    items = [("cancelled" if status == "approved_then_cancelled" else status, amount)
                             for status, amount in items]
                    allocated = approved
                else:
                    historical = max((amount for state, amount in items if state == "approved_then_cancelled"), default=Decimal(0))
                    allocated = approved + max(historical, Decimal("100.00")) + Decimal("25.00")
            currency = "EUR" if key % 13 == 0 else "TRY"
            budget = self.add("budgets", project_id=key, allocated_amount=allocated, currency=currency)
            requester = project["created_by"]
            opportunity_id = project["opportunity_id"]
            # The independent-project actor is synthetic record provenance, not authorization policy.
            decider = users["admin"][0] if opportunity_id is None else opportunities[opportunity_id - 1]["coordinator_id"]
            for position, (status, amount) in enumerate(items):
                submitted = project["starts_at"] + timedelta(days=10 + position)
                expense = self.add(
                    "expenses", budget_id=budget["id"], requester_id=requester, decided_by=None,
                    category=next(categories), amount=amount, status="pending", submitted_at=submitted, decided_at=None,
                )
                if status in ("approved", "rejected", "approved_then_cancelled"):
                    self.change(
                        "expenses", expense, status="rejected" if status == "rejected" else "approved",
                        decided_by=decider, decided_at=submitted + timedelta(days=1),
                    )
                if status in ("cancelled", "approved_then_cancelled"):
                    self.change("expenses", expense, status="cancelled")
                if key == 2 and position in (2, 3):
                    fixture = "expense_approval" if position == 2 else "budget_overflow"
                    self.dataset.fixtures[fixture] = {
                        "expense_id": expense["id"], "budget_id": budget["id"],
                        "amount": format(amount, ".2f"), "available": "42.25", "currency": currency,
                    }
            if key in (5, 6, 7):
                self.dataset.fixtures[{5: "zero_allocation", 6: "expense_free_budget", 7: "fully_consumed_budget"}[key]] = {
                    "project_id": key, "budget_id": budget["id"], "expense_count": len(items),
                    "allocated": format(allocated, ".2f"), "currency": currency,
                }

    def applications(self, projects: list[Row], users: dict[str, list[int]]) -> None:
        eligible = [p for p in projects if p["opportunity_id"] is not None and p["id"] != 3]
        states = ("accepted", "submitted", "under_review", "rejected", "withdrawn")
        applications = []
        for n, project in enumerate(eligible[:self.shape.applications]):
            application = self.add(
                "applications", project_id=project["id"], opportunity_id=project["opportunity_id"],
                submitted_by=project["created_by"], submitted_at=self.reference, status="submitted",
            )
            applications.append(application)
            final_state = states[n % len(states)]
            if final_state in ("accepted", "rejected"):
                self.change("applications", application, status="under_review")
            if final_state != "submitted":
                self.change("applications", application, status=final_state)
        evaluation_counts = {1: 3} | distribution(self.shape.evaluations - 3, [app["id"] for app in applications[2:]])
        evaluator_ids = users["evaluator"]
        for application in applications:
            key = application["id"]
            for n in range(evaluation_counts.get(key, 0)):
                published = n % 3 != 2
                score = (80 + 10 * n) if key == 1 else self.rng.randint(65, 100)
                self.rows["application_evaluations"].append({
                    "application_id": key, "evaluator_id": evaluator_ids[n],
                    "score": Decimal(score) if published else None,
                    "published_at": self.reference if published else None,
                    "feedback": "Kurgu değerlendirme: yöntem ve sunum incelendi." if published else None,
                })
        self.dataset.fixtures["application_without_evaluations"] = {"application_id": 2, "evaluation_count": 0}

    def lifecycle_and_fixtures(
        self, projects: list[Row], team: dict[int, list[int]], users: dict[str, list[int]], closed: list[Row]
    ) -> None:
        for opportunity in closed:
            self.change("opportunities", opportunity, status="closed")
        for project in projects[6:]:
            key = project["id"]
            if project["status"] == "active" and key % 5 in (2, 3):
                self.change("projects", project, status="completed")
                if key % 5 == 3:
                    self.change("projects", project, status="archived")

        candidate = users["student"][-1]
        fanout = projects[1]
        available = projects[2]
        first_budget = self.rows["budgets"][0]
        self.dataset.fixtures.update({
            "project_creator": {"user_id": candidate},
            "empty_progress": {"project_id": 1, "task_count": 0, "progress_percent": "0.00", "budget_count": 0},
            "fan_out": {
                "project_id": fanout["id"], "budget_id": first_budget["id"], "application_id": 1,
                "active_members": len(team[2]), "total_members": 4, "milestones": 3, "tasks": 6,
                "resources": 3, "sessions": 2, "expenses": 5, "eligible_tasks": 4, "done_tasks": 1,
                "progress_percent": "25.00", "currency": "TRY", "allocated": "100.00",
                "approved_total": "57.75", "remaining": "42.25", "evaluations": 3,
                "published_evaluations": 2, "published_average_score": "85.00",
            },
            "full_team": {"project_id": fanout["id"], "active_members": len(team[2]), "capacity": 3, "candidate_id": candidate},
            "spare_team": {"project_id": available["id"], "active_members": len(team[3]), "capacity": 5, "candidate_id": candidate},
            "application_ready": {
                "project_id": available["id"], "opportunity_id": available["opportunity_id"], "leader_id": available["created_by"],
            },
            "student_without_skills": {"user_id": candidate, "skill_count": 0},
            "advisor_without_sessions": {"advisor_id": users["advisor"][-1], "session_count": 0},
            "cross_project_access": {"user_id": fanout["created_by"], "member_project_id": 2, "outside_project_id": 1},
            "masking_profile": {"user_id": candidate, "phone_is_null": True},
        })


    def add_fixture_lookups(self) -> None:
        # Logical keys remain compact in the manifest. Include natural
        # selectors so a restored database can have a different identity offset.
        table_for_key = {
            "project_id": "projects", "member_project_id": "projects", "outside_project_id": "projects",
            "user_id": "users", "advisor_id": "users", "leader_id": "users", "candidate_id": "users",
            "opportunity_id": "opportunities", "budget_id": "budgets", "task_id": "tasks",
            "expense_id": "expenses", "application_id": "applications",
        }
        for fixture in self.dataset.fixtures.values():
            lookups = {}
            for field_name, logical_id in fixture.items():
                if field_name not in table_for_key:
                    continue
                table = table_for_key[field_name]
                row = self.rows[table][logical_id - 1]
                lookup = {"table": table}
                if table == "users":
                    lookup["email"] = row["email"]
                elif table in ("opportunities", "projects"):
                    lookup["title"] = row["title"]
                else:
                    if table == "expenses":
                        budget = self.rows["budgets"][row["budget_id"] - 1]
                        project_id = budget["project_id"]
                        lookup.update(category=row["category"], amount=format(row["amount"], ".2f"))
                    else:
                        project_id = row["project_id"]
                    lookup["project_title"] = self.rows["projects"][project_id - 1]["title"]
                    if table == "tasks":
                        lookup["title"] = row["title"]
                lookups[field_name] = lookup
            fixture["lookups"] = lookups


def generate(
    profile: str, seed: int, reference_time: datetime = DEFAULT_REFERENCE_TIME, *, scale: int = 1
) -> Dataset:
    if profile not in ("smoke", "demo", "scale"):
        raise ValueError("Choose smoke, demo, or scale profile")
    if type(scale) is not int or scale < 1 or (profile != "scale" and scale != 1):
        raise ValueError("Scale must be a positive integer and applies only to the scale profile")
    if reference_time.tzinfo is None or reference_time.utcoffset() is None:
        raise ValueError("Reference time must include a UTC offset")
    reference = reference_time.astimezone(UTC)
    shape = DEMO if profile == "demo" else SMOKE
    if profile == "scale":
        shape = Shape(**{
            key: tuple(n * scale for n in size) if key == "users_by_role"
            else size if key == "skills" else size * scale
            for key, size in vars(SMOKE).items()
        })
    dataset = Dataset(profile, seed, reference, scale)
    builder = DatasetBuilder(dataset, shape)
    users = builder.identity()
    projects, team, closed = builder.projects(users)
    builder.work(projects, team, users)
    builder.finances(projects, users, dataset.rows["opportunities"])
    builder.applications(projects, users)
    builder.lifecycle_and_fixtures(projects, team, users, closed)
    builder.add_fixture_lookups()
    return dataset
