"""Deterministic benchmark profiles isolated from the canonical RH-005 profiles."""

from hashlib import sha256
from pathlib import Path

from alembic import command
from alembic.config import Config
import sqlalchemy as sa

from app.seed.dataset import Dataset, DatasetBuilder, Shape, distribution
from app.seed.loader import TABLES, run_seed
from app.seed.validation import validate_invariants

VERSION = 1
BASE = "0020_audit_enforcement"
SCALES = {"small": 1_000, "medium": 10_000, "large": 100_000}
DISTRIBUTIONS = ("balanced", "skewed")
ALEMBIC = Path(__file__).resolve().parents[3] / "database" / "alembic.ini"


def allocation(scale, profile):
    tasks = SCALES[scale]
    projects = list(range(3, tasks // 100 + 1))
    extra = int((tasks - 6) * 0.30) if profile == "skewed" else 0
    sizes = distribution(tasks - 6 - extra, projects)
    sizes[3] += extra
    return {1: 0, 2: 6, **sizes}


def seed_base(scale, seed, reference):
    n = SCALES[scale] // 100
    shape = Shape(
        users_by_role=(max(n * 2, 24), max(n // 5, 4), 3, 4, 2, 2),
        skills=24, user_skills=n * 4, opportunities=n // 2 + 2, projects=n,
        members=n * 3, project_skills=n * 2, advisors=n - 1, milestones=n * 2,
        tasks=6, resources=n * 2, sessions=n * 2, budgets=n - 1, expenses=n * 5,
        applications=n // 2, evaluations=n,
    )
    dataset = Dataset("benchmark", seed, reference, n)
    builder = DatasetBuilder(dataset, shape)
    users = builder.identity()
    projects, team, closed = builder.projects(users)
    builder.work(projects, team, users)
    builder.finances(projects, users, dataset.rows["opportunities"])
    builder.applications(projects, users)
    # Keep the wall-clock admission window valid for all applications at seed time.
    for opportunity in dataset.rows["opportunities"]:
        opportunity["closes_at"] -= (dataset.closes_at - dataset.opens_at) * (opportunity["id"] % 19) / 100
    builder.lifecycle_and_fixtures(projects, team, users, closed)
    return dataset


def migrate(db, revision, *, downgrade=False):
    config = Config(str(ALEMBIC))
    config.attributes["connection"] = db
    (command.downgrade if downgrade else command.upgrade)(config, revision)


INSERT_TASKS = """
    WITH roster AS (
        SELECT m.project_id, array_agg(m.user_id ORDER BY m.user_id) AS people
        FROM public.project_members m WHERE ended_at IS NULL
        GROUP BY m.project_id
    ), batch AS (
        SELECT p.id, p.starts_at, r.people, g.slot,
               hashint8extended(p.id * 100000 + g.slot, :seed) & 2147483647 AS variant
        FROM public.projects p JOIN roster r ON r.project_id=p.id
        JOIN unnest(CAST(:projects AS bigint[]), CAST(:sizes AS integer[])) q(id, slots) ON p.id=q.id
        CROSS JOIN LATERAL generate_series(1,q.slots) g(slot)
    )
    INSERT INTO public.tasks(project_id, assignee_id, title, priority, status, due_at, updated_at)
    SELECT id, CASE WHEN variant % 11 <> 0 THEN people[1 + (variant % cardinality(people))::int] END,
           format('Benchmark task %s/%s', id, slot),
           (ARRAY['low','normal','high'])[1 + (variant % 3)::int], 'todo',
           CASE WHEN variant % 7 <> 0 THEN starts_at + make_interval(days => 10+(variant % 120)::int) END,
           starts_at + make_interval(secs => (variant % 7776000)::double precision)
    FROM batch ORDER BY id, slot
"""

EVOLVE_TASKS = """
    WITH states AS (
        SELECT id, (ARRAY['todo','in_progress','review','done','cancelled','done','todo','in_progress'])
                  [1 + ((hashint8extended(id, :seed) & 2147483647) % 8)::int] AS state
        FROM public.tasks WHERE id>6
    )
    UPDATE public.tasks t SET status=s.state,
        completed_at=CASE WHEN s.state='done' THEN t.updated_at END
    FROM states s WHERE t.id=s.id AND s.state<>'todo'
"""

AUDIT_HISTORY = """
    INSERT INTO public.audit_logs(actor_id,action,entity_type,entity_id,occurred_at,old_data,new_data)
    SELECT p.created_by,'task_status_changed','task',t.id,t.updated_at,
           jsonb_build_object('status','todo'),jsonb_build_object('status',t.status)
    FROM public.tasks t JOIN public.projects p ON p.id=t.project_id
    JOIN public.project_members m ON (m.project_id,m.user_id)=(p.id,p.created_by)
    WHERE p.status='active' AND m.member_role='leader' AND m.ended_at IS NULL
      AND t.id>6 AND t.status IN ('in_progress','review','done','cancelled') AND mod(t.id,4)=0
    ORDER BY t.updated_at,t.id
"""


def snapshot(db):
    """Hash stored rows incrementally in PK order, with UTC and stable field order."""
    digest = sha256()
    counts = {}
    db.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
    for table in TABLES:
        name = table.name  # Fixed ORM schema, not external input.
        keys = ", ".join(f't."{col.name}"' for col in table.primary_key.columns)
        digest.update(name.encode() + b"\0")
        count = 0
        with db.execute(sa.text(f'SELECT row_to_json(t)::text FROM public."{name}" t ORDER BY {keys}')
                        .execution_options(yield_per=2048)) as result:
            for row in result:
                digest.update(row[0].encode("utf-8") + b"\n")
                count += 1
        counts[name] = count
    return counts, digest.hexdigest()


def prepare(engine, settings, scale, profile, seed, reference):
    with engine.connect() as db:
        migrate(db, "0014_business_functions")
    dataset = seed_base(scale, seed, reference)
    run_seed(engine, settings, engine.url.database, dataset, regression_baseline=True)
    with engine.connect() as db:
        migrate(db, "0019_production_masking")
    sizes = allocation(scale, profile)
    with engine.begin() as db:
        db.exec_driver_sql("SET LOCAL statement_timeout = '180s'")
        db.execute(sa.text(INSERT_TASKS), dict(seed=seed, projects=list(sizes)[2:], sizes=list(sizes.values())[2:]))
        db.execute(sa.text(EVOLVE_TASKS), dict(seed=seed))
        db.exec_driver_sql("""
            UPDATE public.tasks SET status='archived' WHERE id>6 AND status='done' AND mod(id,5)=0
        """)
        violations = validate_invariants(db, historical_schema=True)
        if any(violations.values()):
            raise ValueError("Benchmark domain invariants failed: " + ", ".join(n for n, v in violations.items() if v))
        db.exec_driver_sql(AUDIT_HISTORY)
    with engine.connect() as db:
        migrate(db, BASE)  # The unchanged RH-010 preflight validates all historical audit events.
    with engine.begin() as db:
        counts, fingerprint = snapshot(db)
        observed = dict(db.exec_driver_sql("SELECT project_id,count(*) FROM public.tasks GROUP BY project_id").all())
        if observed != {key: value for key, value in sizes.items() if value} or counts["audit_logs"] < 10:
            raise ValueError("Task allocation or audit cardinality is outside the benchmark contract")
        statuses = dict(db.exec_driver_sql("SELECT status,count(*) FROM public.tasks GROUP BY status").all())
        deadlines = dict(db.exec_driver_sql("""
            SELECT bucket, count(*) FROM (
                SELECT CASE WHEN due_at IS NULL THEN 'no_deadline'
                            ELSE date_trunc('month', due_at AT TIME ZONE 'UTC')::date::text END AS bucket
                FROM public.tasks
            ) deadlines GROUP BY bucket
        """).all())
        db.exec_driver_sql("ANALYZE")
    return {"counts": counts, "fingerprint": fingerprint, "generator_version": VERSION,
            "task_statuses": statuses, "task_deadlines": deadlines, "largest_project_tasks": max(sizes.values()),
            "audit_method": "synthetic task history at 0019, validated by 0020"}
