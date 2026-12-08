from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from psycopg.errors import InsufficientPrivilege, UndefinedObject

MANUAL_SQL = """
-- Run as a Postgres superuser (or a role that can CREATE ROLE) if ensure_db_roles
-- cannot create/alter the readonly role:
CREATE ROLE {readonly} LOGIN PASSWORD '{password}';
GRANT CONNECT ON DATABASE {dbname} TO {readonly};
GRANT USAGE ON SCHEMA public TO {readonly};
GRANT SELECT ON ALL TABLES IN SCHEMA public TO {readonly};
ALTER DEFAULT PRIVILEGES FOR ROLE {app_user} IN SCHEMA public
  GRANT SELECT ON TABLES TO {readonly};
""".strip()


class Command(BaseCommand):
    help = "Ensure pgvector extension and grant SELECT to the readonly role"

    def handle(self, *args, **options):
        readonly = settings.DATABASES["readonly"]["USER"]
        password = settings.DATABASES["readonly"]["PASSWORD"]
        dbname = settings.DATABASES["default"]["NAME"]
        app_user = settings.DATABASES["default"]["USER"]
        manual = MANUAL_SQL.format(
            readonly=readonly,
            password=password,
            dbname=dbname,
            app_user=app_user,
        )

        with connection.cursor() as cur:
            try:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            except InsufficientPrivilege:
                self.stderr.write(
                    self.style.WARNING(
                        "Could not CREATE EXTENSION vector (permission denied). "
                        "Ask a superuser to run: CREATE EXTENSION IF NOT EXISTS vector;"
                    )
                )

            role_ok = self._ensure_role(cur, readonly, password, manual)
            # Grants the app role can usually apply without being a superuser
            try:
                cur.execute(f"GRANT USAGE ON SCHEMA public TO {readonly}")
                cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {readonly}")
                # Future tables created by the app role become visible to readonly
                cur.execute(
                    f"ALTER DEFAULT PRIVILEGES FOR ROLE {app_user} IN SCHEMA public "
                    f"GRANT SELECT ON TABLES TO {readonly}"
                )
                # Also keep session-default privileges for whoever runs migrations
                cur.execute(
                    f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {readonly}"
                )
            except (InsufficientPrivilege, UndefinedObject) as exc:
                self.stderr.write(self.style.WARNING(f"Could not grant readonly privileges: {exc}"))
                self.stdout.write(manual)
                if not role_ok:
                    raise CommandError(
                        "ensure_db_roles could not finish grants. "
                        "Run the manual SQL above as a Postgres superuser."
                    ) from exc

            try:
                cur.execute(f"GRANT CONNECT ON DATABASE {dbname} TO {readonly}")
            except InsufficientPrivilege:
                self.stderr.write(
                    self.style.WARNING(
                        f"Could not GRANT CONNECT ON DATABASE {dbname} "
                        f"(needs superuser or DB owner). Include that line from the manual SQL."
                    )
                )

        self.stdout.write(self.style.SUCCESS(f"Readonly grants applied for role: {readonly}"))

    def _ensure_role(self, cur, readonly: str, password: str, manual: str) -> bool:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [readonly])
        exists = cur.fetchone()
        try:
            if not exists:
                cur.execute(f"CREATE ROLE {readonly} LOGIN PASSWORD %s", [password])
                self.stdout.write(f"Created role {readonly}")
            else:
                cur.execute(f"ALTER ROLE {readonly} WITH PASSWORD %s", [password])
            return True
        except InsufficientPrivilege:
            self.stderr.write(
                self.style.WARNING(
                    f"permission denied to create/alter role '{readonly}'. "
                    "The app DB user is not a superuser (normal for native Postgres). "
                    "Create/alter the role once with a superuser, then re-run this command "
                    "for grants, or run the manual SQL below."
                )
            )
            self.stdout.write(manual)
            return bool(exists)
