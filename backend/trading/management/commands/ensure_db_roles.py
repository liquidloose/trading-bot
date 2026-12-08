from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Ensure pgvector extension and grant SELECT to the readonly role"

    def handle(self, *args, **options):
        user = settings.DATABASES["readonly"]["USER"]
        password = settings.DATABASES["readonly"]["PASSWORD"]
        dbname = settings.DATABASES["default"]["NAME"]
        with connection.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [user])
            exists = cur.fetchone()
            if not exists:
                cur.execute(f"CREATE ROLE {user} LOGIN PASSWORD %s", [password])
            else:
                cur.execute(f"ALTER ROLE {user} WITH PASSWORD %s", [password])
            cur.execute(f"GRANT CONNECT ON DATABASE {dbname} TO {user}")
            cur.execute(f"GRANT USAGE ON SCHEMA public TO {user}")
            cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {user}")
            cur.execute(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {user}"
            )
        self.stdout.write(self.style.SUCCESS(f"Readonly role ready: {user}"))
