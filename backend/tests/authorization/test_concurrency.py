"""Run the same lock and final-state assertions at the authorized CALL boundary."""

import pytest

from procedures.fixtures import call
from procedures.test_concurrency import (
    test_actor_deactivation_while_application_waits,
    test_clock_expires_while_application_waits,
    test_competing_candidates_for_final_team_slot,
    test_competing_expense_approvals,
    test_competing_task_updates_with_same_expected_state,
    test_duplicate_application_submission,
    test_opportunity_close_blocks_application_admission,
    test_opportunity_close_blocks_linked_project_creation,
)
from .conftest import actor


@pytest.fixture
def seeded(authorization_dataset):
    return authorization_dataset


@pytest.fixture
def invoke():
    def restricted_call(connection, name, subject, **params):
        session, effective = actor(connection, subject)
        assert session != effective == "rh_app"
        pid = connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
        print(f"RH009_WRITER pid={pid} session={session} effective={effective} actor={subject} call={name}")
        return call(connection, name, **params)

    return restricted_call
