"""Developer CLI for generating and verifying ResearchHub fixture data."""

from argparse import ArgumentParser, ArgumentTypeError
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.db.session import build_engine
from app.seed.dataset import DEFAULT_REFERENCE_TIME, generate
from app.seed.loader import SeedError, describe, run_seed


def parse_utc(value):
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.tzinfo is None:
            raise ValueError
        return timestamp.astimezone(timezone.utc)
    except (ValueError, OverflowError) as error:
        raise ArgumentTypeError("Supply an ISO timestamp with an explicit UTC offset.") from error


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("smoke", "demo", "scale"), default="smoke")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scale", type=int, default=1)
    parser.add_argument("--reference-time", type=parse_utc, default=DEFAULT_REFERENCE_TIME)
    parser.add_argument("--target")
    parser.add_argument("--manifest", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)

    if not args.dry_run and args.target is None:
        parser.error("--target is required for database operations.")
    if args.scale < 1 or (args.profile != "scale" and args.scale != 1):
        parser.error("--scale must be positive and is only configurable for the scale profile.")

    try:
        dataset = generate(args.profile, args.seed, args.reference_time, scale=args.scale)
        if args.dry_run:
            manifest = {"outcome": "dry-run", **describe(dataset)}
        else:
            settings = Settings()
            engine = build_engine(settings)
            try:
                manifest = run_seed(
                    engine, settings, args.target, dataset, validate_only=args.validate_only
                )
            finally:
                engine.dispose()
        document = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if args.manifest is not None:
            args.manifest.write_text(document, encoding="utf-8")
        sys.stdout.write(document)
    except ValidationError:
        print("Seed refused: check local database environment settings.", file=sys.stderr)
        return 2
    except (SeedError, ValueError, OverflowError) as error:
        print(f"Seed refused: {error}", file=sys.stderr)
        return 2
    except DBAPIError as error:
        code = getattr(error.orig, "sqlstate", None)
        diagnostic = f" (SQLSTATE {code})" if code else ""
        print(f"Seed database operation failed{diagnostic}.", file=sys.stderr)
        return 2
    except OSError:
        print("Could not write the manifest.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
