import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from config.urls import api


def render_openapi_json() -> str:
    schema = api.get_openapi_schema()
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


class Command(BaseCommand):
    help = "Export the Django Ninja OpenAPI schema JSON (stdout, --output, or --check drift)."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--output",
            help="Write formatted OpenAPI JSON to the given file path.",
        )
        parser.add_argument(
            "--check",
            help="Verify the given file path matches the live OpenAPI schema without writing.",
        )

    def handle(self, *args, **options) -> None:
        rendered = render_openapi_json()
        check_path = options.get("check")
        output_path = options.get("output")

        if check_path and output_path:
            raise CommandError("Specify either --output or --check, not both.")

        if check_path:
            target = Path(check_path)
            if not target.is_file():
                raise CommandError(
                    f"OpenAPI schema file not found: {target}. "
                    "Run `python manage.py export_openapi --output <path>` to generate it."
                )
            existing = target.read_text(encoding="utf-8")
            if existing != rendered:
                raise CommandError(
                    f"OpenAPI schema drift detected in {target}. "
                    "Regenerate it with `python manage.py export_openapi`."
                )
            self.stdout.write(self.style.SUCCESS(f"OpenAPI schema is up to date: {target}"))
            return

        if output_path:
            target = Path(output_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Exported OpenAPI schema to {target}"))
            return

        self.stdout.write(rendered, ending="")
