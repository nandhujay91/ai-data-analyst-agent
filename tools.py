
import sqlite3
from pathlib import Path


# --------------------------------------------------
# DATABASE LOCATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "database" / "store.db"


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def connect():
    """Connect to SQLite in read-only mode."""

    if not DB_FILE.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_FILE}"
        )

    connection = sqlite3.connect(
        f"{DB_FILE.as_uri()}?mode=ro",
        uri=True,
        timeout=30
    )

    # Enable SQLite query safety validation.
    connection.set_authorizer(sql_authorizer)

    return connection


# --------------------------------------------------
# SQL AUTHORIZER
# --------------------------------------------------

def sql_authorizer(action, arg1, arg2, database_name, trigger_name):
    """
    Allow read-only SQL operations.

    Permitted:
    - SELECT
    - Reading database tables and views
    - SQL functions
    - Recursive CTE queries

    All other database operations are denied.
    """

    allowed_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }

    # Support recursive CTE queries where available.
    recursive_action = getattr(
        sqlite3,
        "SQLITE_RECURSIVE",
        None
    )

    if recursive_action is not None:
        allowed_actions.add(recursive_action)

    # Block potentially dangerous SQL functions.
    if action == sqlite3.SQLITE_FUNCTION:

        function_name = (arg2 or arg1 or "").lower()

        blocked_functions = {
            "load_extension",
            "writefile",
            "readfile",
        }

        if function_name in blocked_functions:
            return sqlite3.SQLITE_DENY

    if action in allowed_actions:
        return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


# --------------------------------------------------
# RUN SQL QUERY
# --------------------------------------------------

def run_query(query):
    """
    Executes a read-only SQL query.

    Returns:
    - Actual SQL column names
    - A maximum of 50 result rows
    """

    if not isinstance(query, str) or not query.strip():
        return "Error: SQL query cannot be empty."

    conn = None

    try:

        conn = connect()

        cursor = conn.execute(query)

        # Get the actual column names from SQLite.
        columns = [
            column[0]
            for column in cursor.description
        ]

        # Fetch a maximum of 50 rows.
        rows = cursor.fetchmany(50)

        if not rows:
            return "Query executed successfully. No results found."

        # Include column metadata for the agent formatter.
        result_text = (
            "COLUMNS:"
            + "|".join(columns)
            + "\n"
        )

        # Preserve the existing tuple-string row format.
        result_text += "\n".join(
            str(row) for row in rows
        )

        return result_text

    except sqlite3.Error as error:

        return f"SQL Error: {error}"

    except FileNotFoundError as error:

        return f"Database Error: {error}"

    finally:

        if conn is not None:
            conn.close()


# --------------------------------------------------
# OLLAMA FUNCTION CALLING TOOL
# --------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_query",
            "description": (
                "Executes a read-only SQLite query and returns "
                "the actual column names and query results. "
                "Supports SELECT queries and read-only CTE queries. "
                "Database modifications are not permitted. "
                "Returns an error if the query fails."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "A single read-only SQLite SELECT "
                            "or CTE query."
                        )
                    }
                },
                "required": ["query"]
            }
        }
    }
]
