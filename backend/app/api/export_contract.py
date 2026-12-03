"""Export the HTTP contract without starting the app or opening a database."""

import argparse
import json
from secrets import token_urlsafe

from app.core.config import Settings
from app.main import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", choices=("openapi", "inventory"))
    args = parser.parse_args()
    schema = create_app(Settings(
        app_env="testing", auth_enabled=True, postgres_user="rh_app",
        postgres_password="contract-only-app", auth_credentials_password="contract-only-reader",
        auth_signing_key=token_urlsafe(32),
    )).openapi()
    if args.artifact == "openapi":
        print(json.dumps(schema, sort_keys=True, separators=(",", ":")))
        return

    operations = []
    for path, methods in sorted(schema["paths"].items()):
        if not path.startswith("/api/v1/") or path == "/api/v1/info":
            continue
        for method, contract in sorted(methods.items()):
            operations.append({
                "method": method.upper(), "path": path, "operation_id": contract["operationId"],
                "authenticated": {"BearerAuth": []} in contract.get("security", []),
                "statuses": sorted(contract["responses"]),
            })
    print(json.dumps({
        "product_operations": sum(not item["path"].startswith("/api/v1/auth/") for item in operations),
        "operations": operations,
    }, indent=2))


if __name__ == "__main__":
    main()
