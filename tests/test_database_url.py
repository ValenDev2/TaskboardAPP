# DATABASE_URL llega de variables de entorno que se copian y pegan a mano:
# la app tiene que tolerar los errores tipicos y fallar con un mensaje claro.

import pytest

from server.database import normalize_database_url

URL = "postgresql+psycopg2://usuario:clave@host.example.com/neondb?sslmode=require"


@pytest.mark.parametrize("pegado", [
    "postgresql://usuario:clave@host.example.com/neondb?sslmode=require",
    "postgres://usuario:clave@host.example.com/neondb?sslmode=require",
    "  postgresql://usuario:clave@host.example.com/neondb?sslmode=require\n",
    "'postgresql://usuario:clave@host.example.com/neondb?sslmode=require'",
    '"postgresql://usuario:clave@host.example.com/neondb?sslmode=require"',
    "DATABASE_URL='postgresql://usuario:clave@host.example.com/neondb?sslmode=require'",
    "psql 'postgresql://usuario:clave@host.example.com/neondb?sslmode=require'",
])
def test_formas_de_pegar_la_url_de_postgres(pegado):
    assert normalize_database_url(pegado) == URL


def test_sqlite_se_deja_igual():
    assert normalize_database_url("sqlite:///./taskboard.db") == "sqlite:///./taskboard.db"


@pytest.mark.parametrize("invalida", ["", "   ", "no-es-una-url", "mi-clave-secreta@host"])
def test_url_invalida_da_un_error_claro_sin_filtrar_el_valor(invalida):
    with pytest.raises(RuntimeError) as error:
        normalize_database_url(invalida)
    assert "DATABASE_URL no tiene formato de URL valido" in str(error.value)
    assert invalida.strip() == "" or invalida not in str(error.value)
