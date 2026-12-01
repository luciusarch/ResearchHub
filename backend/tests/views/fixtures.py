import json

from procedures.fixtures import execute


def report_row(connection, view, **keys):
    predicate = " AND ".join(f"{column} = :{column}" for column in keys)
    row = execute(connection, f"SELECT * FROM public.{view} WHERE {predicate}", **keys).mappings().one_or_none()
    return dict(row) if row is not None else None


def record(kind, **payload):
    print(f"RH007_{kind} " + json.dumps(payload, sort_keys=True, default=str))
