"""Provision ephemeral Argon2id credentials and select demo targets on an isolated rehearsal DB.

Reads ephemeral passwords from stdin JSON (never from CLI flags and never echoed to stdout) so
seeded accounts (`!RH005-SYNTHETIC-NON-AUTHENTICATING!`) can sign in through the real Argon2id
authentication flow during an isolated RH-027 rehearsal.
"""

from __future__ import annotations

import json
import os
import sys
import psycopg
from app.auth.passwords import hash_password


def build_dsn() -> str:
    user = os.environ["POSTGRES_USER"]
    password = os.environ["POSTGRES_PASSWORD"]
    host = os.environ.get("POSTGRES_HOST", "db")
    port = os.environ.get("POSTGRES_PORT", "5432")
    dbname = os.environ["POSTGRES_DB"]
    return f"postgresql://{user}:{password}@{host}:{port}/{dbname}"


def main() -> int:
    secret_input = json.loads(sys.stdin.read())
    passwords: dict[str, str] = secret_input["passwords"]

    with psycopg.connect(build_dsn(), autocommit=False) as conn:
        with conn.cursor() as cur:
            # 1. Verify runtime role attributes (non-superuser, nobypassrls)
            cur.execute(
                """
                SELECT rolsuper, rolbypassrls, rolcanlogin
                FROM pg_roles WHERE rolname = 'rh_app'
                """
            )
            role_row = cur.fetchone()
            if role_row != (False, False, True):
                raise SystemExit(f"unexpected rh_app role flags: {role_row}")

            # 2. Pick an active project with a student leader and a todo/in_progress task on page 1
            cur.execute(
                """
                SELECT p.id, p.title, u.id, u.email, t.id, t.title, t.status
                FROM public.projects p
                LEFT JOIN public.opportunities o ON o.id = p.opportunity_id
                JOIN public.project_members pm
                  ON pm.project_id = p.id AND pm.member_role = 'leader' AND pm.ended_at IS NULL
                JOIN public.users u
                  ON u.id = pm.user_id AND u.is_active = true
                JOIN public.user_roles ur
                  ON ur.user_id = u.id
                JOIN public.roles r
                  ON r.id = ur.role_id AND r.code = 'student'
                JOIN LATERAL (
                    SELECT tk.id, tk.title, tk.status
                    FROM public.tasks tk
                    WHERE tk.project_id = p.id
                    ORDER BY tk.updated_at DESC, tk.id DESC
                    LIMIT 12
                ) t ON t.status IN ('todo', 'in_progress')
                WHERE p.status = 'active'
                  AND (
                      SELECT count(*) FROM public.project_members pm2
                      WHERE pm2.project_id = p.id AND pm2.ended_at IS NULL
                  ) < COALESCE(o.max_team_size, p.independent_team_limit)
                  AND NOT EXISTS (
                      SELECT 1 FROM public.user_roles ur2
                      JOIN public.roles r2 ON r2.id = ur2.role_id
                      WHERE ur2.user_id = u.id AND r2.code IN ('admin', 'coordinator', 'advisor')
                  )
                ORDER BY p.id ASC, t.id DESC
                LIMIT 1
                """
            )
            row = cur.fetchone()
            if not row:
                raise SystemExit("could not locate active student-led project with open top-12 task")
            active_proj_id, active_proj_title, leader_id, leader_email, task_id, task_title, task_status = row

            # 3. Ensure active_proj_id has at least 1 open skill gap and pick an eligible non-member student candidate
            cur.execute("SELECT id FROM public.skills ORDER BY id ASC LIMIT 1")
            skill_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO public.project_skills (project_id, skill_id, required_level, required_count)
                VALUES (%s, %s, 2, 5)
                ON CONFLICT (project_id, skill_id)
                DO UPDATE SET required_count = GREATEST(public.project_skills.required_count, 5),
                              required_level = LEAST(public.project_skills.required_level, 2)
                """,
                (active_proj_id, skill_id),
            )
            cur.execute(
                """
                SELECT u.id, u.email, u.display_name
                FROM public.users u
                JOIN public.user_roles ur ON ur.user_id = u.id
                JOIN public.roles r ON r.id = ur.role_id AND r.code = 'student'
                WHERE u.is_active = true
                  AND u.id <> %s
                  AND NOT EXISTS (
                      SELECT 1 FROM public.project_members pm
                      WHERE pm.project_id = %s AND pm.user_id = u.id
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM public.user_roles ur2
                      JOIN public.roles r2 ON r2.id = ur2.role_id
                      WHERE ur2.user_id = u.id AND r2.code IN ('admin', 'coordinator', 'advisor')
                  )
                ORDER BY u.id ASC
                LIMIT 1
                """,
                (leader_id, active_proj_id),
            )
            cand_row = cur.fetchone()
            if not cand_row:
                raise SystemExit("could not locate eligible student candidate")
            candidate_id, candidate_email, candidate_name = cand_row
            cur.execute(
                """
                INSERT INTO public.user_skills (user_id, skill_id, proficiency)
                VALUES (%s, %s, 5)
                ON CONFLICT (user_id, skill_id) DO UPDATE SET proficiency = 5
                """,
                (candidate_id, skill_id),
            )

            # 4. Pick an open opportunity for linked project creation & application flow
            cur.execute(
                """
                SELECT id, title
                FROM public.opportunities
                WHERE status = 'open' AND closes_at > now() + interval '1 day'
                ORDER BY closes_at ASC, id ASC
                LIMIT 1
                """
            )
            opp_row = cur.fetchone()
            if not opp_row:
                raise SystemExit("could not locate open opportunity")
            opp_id, opp_title = opp_row

            # 5. Pick an active coordinator & an active project budget with >= 25.00 remaining, insert 1 fresh pending expense
            cur.execute(
                """
                SELECT u.id, u.email
                FROM public.users u
                JOIN public.user_roles ur ON ur.user_id = u.id
                JOIN public.roles r ON r.id = ur.role_id AND r.code = 'coordinator'
                WHERE u.is_active = true
                ORDER BY u.id ASC
                LIMIT 1
                """
            )
            coord_id, coord_email = cur.fetchone()

            cur.execute(
                """
                SELECT b.id, b.project_id, p.title, b.currency, pm.user_id,
                       to_char(public.fn_get_remaining_budget(b.project_id), 'FM999999990.00')
                FROM public.budgets b
                JOIN public.projects p ON p.id = b.project_id
                JOIN public.project_members pm
                  ON pm.project_id = p.id AND pm.member_role = 'leader' AND pm.ended_at IS NULL
                WHERE p.status = 'active'
                  AND public.fn_get_remaining_budget(b.project_id) >= 25.00
                ORDER BY b.project_id ASC
                LIMIT 1
                """
            )
            bud_row = cur.fetchone()
            if not bud_row:
                raise SystemExit("could not locate active project budget with >= 25.00 remaining")
            budget_id, budget_proj_id, budget_proj_title, budget_currency, req_user_id, rem_before = bud_row
            expense_category = "RH-027 Canlı Demo Saha Ölçümü"
            cur.execute(
                """
                INSERT INTO public.expenses (budget_id, requester_id, category, amount, status, submitted_at)
                VALUES (%s, %s, %s, 15.00, 'pending', clock_timestamp())
                RETURNING id
                """,
                (budget_id, req_user_id, expense_category),
            )
            expense_id = cur.fetchone()[0]

            # 6. Pick an active admin account distinct from coordinator
            cur.execute(
                """
                SELECT u.id, u.email
                FROM public.users u
                JOIN public.user_roles ur ON ur.user_id = u.id
                JOIN public.roles r ON r.id = ur.role_id AND r.code = 'admin'
                WHERE u.is_active = true
                  AND u.id <> %s
                ORDER BY u.id ASC
                LIMIT 1
                """,
                (coord_id,),
            )
            admin_row = cur.fetchone()
            if not admin_row:
                # Fallback if single seeded admin also holds coordinator role: select another coordinator or reuse password
                cur.execute(
                    """
                    SELECT u.id, u.email
                    FROM public.users u
                    JOIN public.user_roles ur ON ur.user_id = u.id
                    JOIN public.roles r ON r.id = ur.role_id AND r.code = 'admin'
                    WHERE u.is_active = true
                    ORDER BY u.id ASC
                    LIMIT 1
                    """
                )
                admin_row = cur.fetchone()
            admin_id, admin_email = admin_row

            # 7. Set real Argon2id hashes for the 4 rehearsal accounts
            for role_key, uid in (
                ("leader", leader_id),
                ("candidate", candidate_id),
                ("coordinator", coord_id),
                ("admin", admin_id),
            ):
                cur.execute(
                    "UPDATE public.users SET password_hash = %s WHERE id = %s",
                    (hash_password(passwords[role_key]), uid),
                )

            cur.execute("SELECT current_setting('server_version'), (SELECT version_num FROM public.alembic_version)")
            pg_version, alembic_rev = cur.fetchone()

        conn.commit()

    output = {
        "postgres_version": pg_version,
        "alembic_revision": alembic_rev,
        "rh_app_role_verified": True,
        "accounts": {
            "leader": {"id": str(leader_id), "email": leader_email},
            "candidate": {"id": str(candidate_id), "email": candidate_email, "display_name": candidate_name},
            "coordinator": {"id": str(coord_id), "email": coord_email},
            "admin": {"id": str(admin_id), "email": admin_email},
        },
        "targets": {
            "active_project_id": str(active_proj_id),
            "active_project_title": active_proj_title,
            "task_id": str(task_id),
            "task_title": task_title,
            "task_initial_status": task_status,
            "open_opportunity_id": str(opp_id),
            "open_opportunity_title": opp_title,
            "budget_project_id": str(budget_proj_id),
            "budget_project_title": budget_proj_title,
            "budget_currency": budget_currency,
            "remaining_before": rem_before,
            "expense_id": str(expense_id),
            "expense_category": expense_category,
            "expense_amount": "15.00",
        },
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
