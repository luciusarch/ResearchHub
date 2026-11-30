import pytest

from .fixtures import LATER, START, add_member, add_opportunity, add_project, execute, expect_error, reject


def end_member(connection, project, member):
    execute(connection, """
        UPDATE project_members SET ended_at = :ending WHERE project_id = :project AND user_id = :member
    """, ending=LATER, project=project, member=member)


def test_project_creation_commit_and_missing_leader_rollback(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        valid = add_project(connection, owner)

    with expect_error("P2001", "rh004_active_leader"), integrity_engine.begin() as connection:
        add_project(connection, owner, leader=False)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT id FROM projects").scalars().all() == [valid]
        assert execute(connection, """
            SELECT user_id FROM project_members WHERE project_id = :project AND member_role = 'leader'
        """, project=valid).scalar_one() == owner


@pytest.mark.parametrize("operation", [
    "DELETE FROM project_members WHERE project_id = :project AND user_id = :owner",
    "UPDATE project_members SET ended_at = joined_at WHERE project_id = :project AND user_id = :owner",
    "UPDATE project_members SET member_role = 'member' WHERE project_id = :project AND user_id = :owner",
], ids=["delete", "end", "demote"])
def test_removing_only_active_leader_fails_commit(integrity_engine, participants, operation):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)

    with expect_error("P2001", "rh004_active_leader"), integrity_engine.begin() as connection:
        execute(connection, operation, project=project, owner=owner)

    with integrity_engine.connect() as connection:
        assert execute(connection, """
            SELECT member_role, ended_at FROM project_members WHERE project_id = :project AND user_id = :owner
        """, project=project, owner=owner).one() == ("leader", None)


def test_leader_unique_transfer_and_archiving(integrity_engine, participants):
    owner, peer, reserve, visitor = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner, capacity=3)
        add_member(connection, project, peer)
        add_member(connection, project, reserve, role="leader", ended=LATER)
        reject(connection, "23505", "ux_project_members_active_leader", """
            UPDATE project_members SET member_role = 'leader' WHERE project_id = :p AND user_id = :peer
        """, p=project, peer=peer)
        with expect_error("P2001", "rh004_active_leader"), connection.begin_nested():
            end_member(connection, project, owner)
            execute(connection, "SET CONSTRAINTS ALL IMMEDIATE")
        execute(connection, """
            UPDATE project_members SET member_role = 'member' WHERE project_id = :p AND user_id = :owner
        """, p=project, owner=owner)
        execute(connection, """
            UPDATE project_members SET member_role = 'leader' WHERE project_id = :p AND user_id = :peer
        """, p=project, peer=peer)

    with integrity_engine.begin() as connection:
        assert execute(connection, """
            SELECT user_id FROM project_members
            WHERE project_id = :p AND member_role = 'leader' AND ended_at IS NULL
        """, p=project).scalar_one() == peer
        execute(connection, "UPDATE projects SET status = 'active' WHERE id = :p", p=project)
        execute(connection, "UPDATE projects SET status = 'completed' WHERE id = :p", p=project)
        with expect_error("P2001", "rh004_active_leader"), connection.begin_nested():
            end_member(connection, project, peer)
            execute(connection, "SET CONSTRAINTS ALL IMMEDIATE")
        execute(connection, "UPDATE projects SET status = 'archived' WHERE id = :p", p=project)
        end_member(connection, project, peer)
        execute(connection, "UPDATE projects SET independent_team_limit = 1 WHERE id = :p", p=project)
        with expect_error("P2001", "rh004_team_capacity"), connection.begin_nested():
            add_member(connection, project, visitor)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT status FROM projects WHERE id = :p", p=project).scalar_one() == "archived"
        assert execute(connection, """
            SELECT member_role FROM project_members WHERE project_id = :p AND ended_at IS NULL
        """, p=project).scalar_one() == "member"


def test_independent_capacity_limit_upsert_and_interval(integrity_engine, participants):
    owner, peer, reserve, visitor = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner, capacity=2)
        add_member(connection, project, peer, ended=LATER)
        add_member(connection, project, reserve)
        with expect_error("P2001", "rh004_team_capacity"), connection.begin_nested():
            add_member(connection, project, visitor)
        with expect_error("P2001", "rh004_team_capacity"), connection.begin_nested():
            execute(connection, """
                UPDATE project_members SET ended_at = NULL WHERE project_id = :p AND user_id = :peer
            """, p=project, peer=peer)
        reject(connection, "P2001", "rh004_team_capacity",
               "UPDATE projects SET independent_team_limit = 1 WHERE id = :p", p=project)
        reject(connection, "23514", "ck_project_members_interval", """
            UPDATE project_members SET ended_at = joined_at - interval '1 second'
            WHERE project_id = :p AND user_id = :reserve
        """, p=project, reserve=reserve)

        execute(connection, """
            INSERT INTO project_members (project_id, user_id, member_role, joined_at)
            VALUES (:p, :reserve, 'member', :start) ON CONFLICT (project_id, user_id) DO NOTHING
        """, p=project, reserve=reserve, start=START)
        end_member(connection, project, reserve)
        execute(connection, """
            INSERT INTO project_members (project_id, user_id, member_role, joined_at)
            VALUES (:p, :peer, 'member', :start)
            ON CONFLICT (project_id, user_id) DO UPDATE SET ended_at = NULL
        """, p=project, peer=peer, start=START)

    with integrity_engine.connect() as connection:
        assert set(execute(connection, """
            SELECT user_id FROM project_members WHERE project_id = :p AND ended_at IS NULL
        """, p=project).scalars()) == {owner, peer}


def test_linked_capacity_checks_every_project_and_multirow_dml(integrity_engine, participants):
    owner, peer, reserve, visitor = participants
    with integrity_engine.begin() as connection:
        opportunity = add_opportunity(connection, owner, limit=2)
        first = add_project(connection, owner, opportunity=opportunity)
        second = add_project(connection, owner, opportunity=opportunity)
        reject(connection, "P2001", "rh004_team_capacity", """
            INSERT INTO project_members (project_id, user_id, member_role, joined_at)
            VALUES (:p, :reserved, 'member', :start), (:p, :visitor, 'member', :start)
        """, p=second, reserved=reserve, visitor=visitor, start=START)
        assert execute(connection, """
            SELECT count(*) FROM project_members WHERE project_id = :p
        """, p=second).scalar_one() == 1

        add_member(connection, second, peer)
        reject(connection, "P2001", "rh004_team_capacity", """
            UPDATE opportunities SET max_team_size = 1 WHERE id = :o
        """, o=opportunity)
        reject(connection, "23514", "ck_projects_team_limit", """
            UPDATE projects SET independent_team_limit = 99 WHERE id = :p
        """, p=first)
        reject(connection, "P2001", "rh004_project_identity", """
            UPDATE projects SET opportunity_id = NULL, independent_team_limit = 2 WHERE id = :p
        """, p=first)
        reject(connection, "P2001", "rh004_member_identity", """
            UPDATE project_members SET project_id = :other WHERE project_id = :p AND user_id = :peer
        """, other=first, p=second, peer=peer)
        end_member(connection, second, peer)
        execute(connection, "UPDATE opportunities SET max_team_size = 1 WHERE id = :o", o=opportunity)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT max_team_size FROM opportunities WHERE id = :o", o=opportunity).scalar_one() == 1


def test_account_inactivity_and_status_boundaries(integrity_engine, participants):
    owner, peer, _, _ = participants
    with integrity_engine.begin() as connection:
        with expect_error("P2001", "rh004_project_status"), connection.begin_nested():
            add_project(connection, owner, leader=False, state="completed")
        with expect_error("P2001", "rh004_opportunity_status"), connection.begin_nested():
            add_opportunity(connection, owner, state="closed")

        opportunity = add_opportunity(connection, owner, state="draft")
        project = add_project(connection, owner)
        add_member(connection, project, peer)
        execute(connection, "UPDATE users SET is_active = false WHERE id IN (:owner, :peer)", owner=owner, peer=peer)
        reject(connection, "P2001", "rh004_project_status",
               "UPDATE projects SET status = 'completed' WHERE id = :p", p=project)
        reject(connection, "P2001", "rh004_opportunity_status",
               "UPDATE opportunities SET status = 'closed' WHERE id = :o", o=opportunity)
        execute(connection, "UPDATE opportunities SET status = 'open' WHERE id = :o", o=opportunity)
        execute(connection, "UPDATE opportunities SET status = 'closed' WHERE id = :o", o=opportunity)
        reject(connection, "P2001", "rh004_opportunity_status",
               "UPDATE opportunities SET status = 'open' WHERE id = :o", o=opportunity)

    with integrity_engine.connect() as connection:
        assert execute(connection, """
            SELECT count(*) FROM project_members WHERE project_id = :p AND ended_at IS NULL
        """, p=project).scalar_one() == 2


@pytest.mark.parametrize("isolation", ["REPEATABLE READ", "SERIALIZABLE"])
def test_integrity_writes_reject_stronger_snapshot_isolation(integrity_engine, participants, isolation):
    owner, _, _, _ = participants
    with integrity_engine.connect().execution_options(isolation_level=isolation) as connection:
        with expect_error("0A000", "rh004_write_isolation"), connection.begin():
            assert execute(connection, "SHOW transaction_isolation").scalar_one() == isolation.lower()
            assert execute(connection, "SELECT count(*) FROM projects").scalar_one() == 0
            add_project(connection, owner)

    with integrity_engine.begin() as connection:
        assert execute(connection, "SELECT count(*) FROM projects").scalar_one() == 0
        assert execute(connection, "SHOW transaction_isolation").scalar_one() == "read committed"
        add_project(connection, owner)


def test_null_and_truncate_do_not_bypass_team_integrity(integrity_engine, participants):
    owner, peer, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        reject(connection, "23502", None, """
            INSERT INTO project_members (project_id, user_id, member_role, joined_at)
            VALUES (:project, :peer, NULL, :start)
        """, project=project, peer=peer, start=START)

    with integrity_engine.begin() as connection:
        # Run after the leader trigger has fired so PostgreSQL reaches the
        # application TRUNCATE guard instead of rejecting pending trigger events.
        reject(connection, "P2001", "rh004_truncate", "TRUNCATE project_members CASCADE")
        reject(connection, "P2001", "rh004_project_delete",
               "DELETE FROM projects WHERE id = :project", project=project)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT count(*) FROM projects").scalar_one() == 1
        assert execute(connection, "SELECT count(*) FROM project_members").scalar_one() == 1
