from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from psycopg.errors import InsufficientPrivilege


@pytest.mark.django_db
def test_ensure_db_roles_prints_manual_sql_on_alter_denied():
    """When ALTER ROLE is denied, command should warn and print manual SQL (not crash silently)."""
    out = StringIO()
    err = StringIO()

    real_cursor = MagicMock()
    # SELECT role exists -> True; then ALTER raises
    real_cursor.fetchone.return_value = (1,)

    def execute(sql, params=None):
        sql_l = str(sql).lower()
        if "alter role" in sql_l or "create role" in sql_l:
            raise InsufficientPrivilege("permission denied to alter role")
        return None

    real_cursor.execute.side_effect = execute
    real_cursor.__enter__ = lambda s: s
    real_cursor.__exit__ = MagicMock(return_value=False)

    with patch("trading.management.commands.ensure_db_roles.connection") as conn:
        conn.cursor.return_value = real_cursor
        # Role exists so grants can continue; should succeed overall
        call_command("ensure_db_roles", stdout=out, stderr=err)

    combined = out.getvalue() + err.getvalue()
    assert "permission denied" in combined.lower() or "ALTER DEFAULT PRIVILEGES" in combined
    assert "trading_readonly" in combined or "READONLY" in combined.upper() or "manual" in combined.lower() or "GRANT SELECT" in combined
