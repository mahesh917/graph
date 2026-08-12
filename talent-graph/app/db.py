"""
Thin wrapper around the official Neo4j Python driver, pointed at CognoDB
(CognoDB speaks openCypher over Bolt 5.x, so the standard driver works unmodified).

Centralising connection handling here means every route gets the same
graceful-degradation behaviour if the database is unreachable, instead of
each endpoint reinventing try/except blocks around raw driver calls.
"""
from contextlib import contextmanager

from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

from .config import settings


class DatabaseUnavailable(Exception):
    """Raised when CognoDB cannot be reached or credentials are rejected."""


class Database:
    def __init__(self, uri: str, user: str, password: str, database: str | None = None):
        self._uri = uri
        self._user = user
        self._password = password
        self._database = database
        self._driver = None

    def connect(self):
        if self._driver is None:
            self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))
        return self._driver

    def close(self):
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> None:
        """Call at startup to fail fast (with a clear message) if misconfigured."""
        try:
            self.connect().verify_connectivity()
        except (ServiceUnavailable, AuthError) as exc:
            raise DatabaseUnavailable(str(exc)) from exc

    @contextmanager
    def session(self):
        try:
            driver = self.connect()
            session = driver.session(database=self._database) if self._database else driver.session()
        except (ServiceUnavailable, AuthError) as exc:
            raise DatabaseUnavailable(str(exc)) from exc

        try:
            yield session
        except (ServiceUnavailable, AuthError) as exc:
            raise DatabaseUnavailable(str(exc)) from exc
        finally:
            session.close()

    def run_read(self, query: str, **params):
        """Run a parameterised read query, return a list of dict records."""
        with self.session() as session:
            result = session.run(query, **params)
            return [record.data() for record in result]

    def run_write(self, query: str, **params):
        with self.session() as session:
            result = session.run(query, **params)
            return [record.data() for record in result]


db = Database(
    uri=settings.neo4j_uri,
    user=settings.neo4j_user,
    password=settings.neo4j_password,
    database=settings.neo4j_database,
)
