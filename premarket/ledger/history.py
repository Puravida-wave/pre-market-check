"""The history: the records of the app, kept in a database that only ever takes new rows, for as long as compliance asks.

    python3 -m premarket history sync     add what runs/, memory/ and config/ hold now that the history does not hold yet, and a receipt of feedback/notes/
    python3 -m premarket history verify   check the whole chain, the triggers and the sealed files: "History intact: N rows." or where it breaks
    python3 -m premarket history seal     write the rows added since the last seal to a new file in <folder>/sealed/, never over an old one

The files under runs/ stay as they are, and nothing else in the app changes because of this. Where each record comes from, and what is kept
of it, is in premarket/ledger/sources.py. The tables and the SQLite parts are in premarket/ledger/schema.sql.

What the history keeps is who, what, when and where (the file and the line), and the sha256 of what a check used: never a value of the client's
files, and never text that may quote one. A record that holds such text is kept with its sha256 in its place: so is an item's id (its check and
the sha256 of the id), and what the agent asked for (the path of a call, the helper it named) unless the project has it. So the history can be kept
for as long as compliance asks without becoming a second copy of the desk's data. A row of a table this rule changed carries `"shape": 2` in its body;
a row written before the rule has none, may hold values, and is never rewritten. `verify`, `seal` and the readers take both.

One table, `history`, holds every row. A row is added and never changed: the database refuses UPDATE and DELETE (and an INSERT that would
write over a row) with triggers, and each row holds the sha256 of the row before it, so a changed or removed row breaks the chain and
`verify` finds it. The hash is worked out here, from canonical JSON, never by the database. A record a run rewrote, when it has changed, is
added again as a new row whose `replaces` is the row it stands in for.

`sync` is the one writer. It takes the database's write lock first and reads the files inside it, so two syncs at once add each record
once, and it is idempotent: a record already there as it is adds nothing.

SQLite rewrites pages of its file in place, so the live database cannot sit on write-once (WORM) storage. It stays on the server's own
disk, and `seal` writes the rows to files that never change, which IT copies to write-once storage. `verify` checks the live database
against every sealed file, so a row removed or changed in the database after it was sealed is found.

Every call to the database is in this file, behind `Store` (open, append, rows, counts, newest, latest, tail, writing, schema_problems, close). The firm
that moves the history to its own database writes another class with those methods, and the rest of this file does not change.

Who calls `sync`: the end of the commands run, recheck, approve, confirm, set and skill accept (`catch_up`), the end of every scheduled job
(premarket/schedule/schedule.py), and the desk dashboard after each decision, note or limit a person records in it and at the end of each run of the
agents, recheck or scheduler it started (app/backend/desk/sources/history.py), all through `sync_safely`, which never raises and gives the
sentences to say. Still to call it, as a follow-up: at the end of a run of the agents started from a terminal (`./pm agent`), and after a
decision in the workshop's practice app (premarket/practice/).
"""
from __future__ import annotations

import dataclasses
import hashlib
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from itertools import zip_longest
from pathlib import Path
from typing import Any, ContextManager, Dict, Iterable, Iterator, List, Optional, Protocol, Tuple

from premarket.core import atomic
from premarket.ledger.sources import Record, TABLES, canonical, collect, parse_json
from premarket.core.textutil import complain, plural, say
from premarket.core.timeutil import iso_z

CONFIG_FILE = "history.json"          # in config/: {"folder": "history"} says where the history lives
DEFAULT_FOLDER = "history"            # under the repo's root
DATABASE = "history.db"
SEALED = "sealed"                     # the folder of sealed files, inside the history's folder
SCHEMA = Path(__file__).with_name("schema.sql")
TABLES_SECTION = "tables (portable)"
PRAGMAS_SECTION = "pragmas (SQLite only)"
TRIGGERS_SECTION = "triggers and views (SQLite only)"
GENESIS = "0" * 64                    # the prev_hash of the first row
BUSY_SECONDS = 30                     # how long a program waits for another that is writing before it says the history is busy
SEALED_NAME = re.compile(r"(\d{10})-(\d{10})\.jsonl")
SELECT = "SELECT seq, table_name, record_key, recorded_at, source, body, prev_hash, hash, replaces FROM history"
TEMPORARY = ".tmp-"                   # what atomic.write_new names the file it writes before it links it into place


class HistoryError(Exception):
    """The history cannot be read, written or checked. The message says why in plain words, and whether anything was changed."""


class NoHistory(HistoryError):
    """There is no history database yet."""


class NotIntact(HistoryError):
    """The history is not as the program wrote it, so it is left as it is."""


@dataclass(frozen=True)
class Row:
    """One row of the history, as the table holds it. `body` is canonical JSON text."""
    seq: int
    table_name: str
    record_key: str
    recorded_at: str
    source: str
    body: str
    prev_hash: str
    hash: str
    replaces: int


@dataclass(frozen=True)
class Synced:
    """What a sync did: the rows added for each table (a table with none is not listed), how many rows the history holds, and a sentence
    for each file that could not be read."""
    added: Dict[str, int]
    total: int
    problems: Tuple[str, ...]


@dataclass(frozen=True)
class Verdict:
    """What a check found: how many rows of the database were whole, the sentences for what is not, and how much of it is sealed."""
    rows: int
    problems: Tuple[str, ...]
    sealed_rows: int = 0
    sealed_files: int = 0


@dataclass(frozen=True)
class Sealed:
    """What a seal wrote: the file (None when there was nothing new), the first and last row in it, and how many rows."""
    path: Optional[Path]
    first: int
    last: int
    rows: int


# ---- the chain: worked out here, never by the database ---------------------------------------------------------------
def row_hash(row: Row) -> str:
    """The sha256 of a row's other eight fields, as canonical JSON, in hex."""
    return hash_of({name: value for name, value in dataclasses.asdict(row).items() if name != "hash"})


def hash_of(fields: Dict[str, Any]) -> str:
    """The sha256 of canonical JSON text of `fields`, in hex."""
    return hashlib.sha256(canonical(fields).encode("ascii")).hexdigest()


def link(tail: Optional[Row], table_name: str, record_key: str, recorded_at: str, source: str, body: str, replaces: int) -> Row:
    """The row that follows `tail` (the first row when there is none), with its hash."""
    start = Row(1 if tail is None else tail.seq + 1, table_name, record_key, recorded_at, source, body,
                GENESIS if tail is None else tail.hash, "", replaces)
    return dataclasses.replace(start, hash=row_hash(start))


def row_problem(row: Row, expected: int, previous: str, latest: Optional[Dict[Tuple[str, str], int]]) -> Optional[str]:
    """The sentence for what is wrong with a row that should be row `expected`, following a row whose hash is `previous`, or None.
    `latest` is {(table, key): the seq of its newest row so far}, to check what the row replaces. None skips that check."""
    if row.seq != expected:
        if row.seq > expected:
            return "Rows are not in order: after row %d comes row %d. A row between them was removed." % (expected - 1, row.seq)
        return "Row %d is out of order: it comes where row %d should be." % (row.seq, expected)
    if row.hash != row_hash(row):
        return "Row %d was changed after it was written: its fingerprint does not match what it holds." % row.seq
    if row.prev_hash != previous:
        return ("Row %d does not follow row %d: the fingerprint it holds of the row before it is not that row's. A row between them was "
                "changed or removed." % (row.seq, row.seq - 1))
    if latest is not None:
        earlier = latest.get((row.table_name, row.record_key), 0)
        if row.replaces != earlier:
            return ("Row %d replaces row %d, which is not the earlier version of the same record (that is row %d)." % (row.seq, row.replaces, earlier)
                    if earlier else "Row %d replaces row %d, but it is the first version of its record." % (row.seq, row.replaces))
    return None


def walk(rows: Iterable[Row], first: int, previous: str, latest: Optional[Dict[Tuple[str, str], int]]) -> Tuple[int, Optional[str]]:
    """Check rows that should run on from row `first`, the first one holding `previous` as the hash of the row before it. Returns how many
    were whole and the sentence for the first one that is not (None when all are). Stops at the first that is not."""
    whole, expected = 0, first
    for row in rows:
        problem = row_problem(row, expected, previous, latest)
        if problem is not None:
            return whole, problem
        if latest is not None:
            latest[(row.table_name, row.record_key)] = row.seq
        whole, expected, previous = whole + 1, expected + 1, row.hash
    return whole, None


# ---- the interface to a database -------------------------------------------------------------------------------------
class Store(Protocol):
    """What the history needs of a database. SqliteStore is the one that ships."""

    def writing(self) -> ContextManager[None]:
        """Everything done inside is written together, and one writer at a time: a second one waits."""

    def tail(self) -> Optional[Row]:
        """The last row, or None when there are none."""

    def latest(self, table_name: str, record_key: str) -> Optional[Row]:
        """The newest row of a record, or None."""

    def append(self, row: Row) -> None:
        """Add a row. Only inside `writing`."""

    def rows(self, first: int = 1, last: Optional[int] = None) -> Iterator[Row]:
        """The rows from `first` to `last` (to the end when None), oldest first."""

    def counts(self) -> Dict[str, int]:
        """How many rows each table holds, for the tables that hold any."""

    def newest(self, count: int, skip: int = 0) -> List[Row]:
        """The `count` newest rows, newest first, after the `skip` newest. A count or a skip below 0 is a ValueError."""

    def schema_problems(self) -> List[str]:
        """A sentence for each way the database is not as the program made it."""

    def close(self) -> None: ...


@lru_cache(maxsize=None)
def schema_sections() -> Dict[str, str]:
    """The sections of schema.sql by name: the tables (plain SQL), then the SQLite pragmas, then its triggers and views."""
    parts = re.split(r"^-- section: (.+)$", SCHEMA.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {parts[number].strip(): parts[number + 1] for number in range(1, len(parts), 2)}


def statements(sql: str) -> Iterator[str]:
    """The statements of a piece of SQL, one at a time. A line is added until what is held is a whole statement, which keeps the
    semicolons inside a trigger in the trigger."""
    held = ""
    for line in sql.splitlines(keepends=True):
        held += line
        if sqlite3.complete_statement(held):
            yield held.strip()
            held = ""


def objects_of(connection: sqlite3.Connection) -> Dict[Tuple[str, str], str]:
    """{(kind, name): its definition on one line} for the tables, indexes and triggers of a database. Views are for reading: they are not
    part of what makes the history safe, and a person may add their own."""
    found = connection.execute("SELECT type, name, sql FROM sqlite_master WHERE type IN ('table', 'index', 'trigger') AND sql IS NOT NULL")
    return {(kind, name): " ".join(sql.split()) for kind, name, sql in found}


@lru_cache(maxsize=None)
def made_objects() -> Dict[Tuple[str, str], str]:
    """What a database made by this program holds, from the schema file, worked out once in memory."""
    reference = sqlite3.connect(":memory:", isolation_level=None)
    try:
        sections = schema_sections()
        for statement in statements(sections[TABLES_SECTION] + "\n" + sections[TRIGGERS_SECTION]):
            reference.execute(statement)
        return objects_of(reference)
    finally:
        reference.close()


class SqliteStore:
    """The history in a SQLite file: <folder>/history.db."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    @classmethod
    def open(cls, folder: Path, create: bool, read_only: bool) -> "SqliteStore":
        """The history in `folder`. With `create` a new database is made when there is none (its tables, its triggers and its views, in one
        step, so two programs that start together make it once). Without it a missing database is NoHistory. `read_only` opens it so
        that nothing can be written. Raises HistoryError."""
        database = folder / DATABASE
        if not create and not database.is_file():
            raise NoHistory("There is no history yet: %s does not exist. `python3 -m premarket history sync` makes it." % database)
        try:
            if create:
                folder.mkdir(parents=True, exist_ok=True)
            target = "%s?mode=ro" % database.resolve().as_uri() if read_only else str(database)
            connection = sqlite3.connect(target, uri=read_only, timeout=BUSY_SECONDS, isolation_level=None)
        except (OSError, sqlite3.Error) as problem:
            raise HistoryError("The history at %s cannot be opened (%s)." % (database, problem)) from problem
        store = cls(connection)
        try:
            with store._guarded():
                if not read_only:
                    store._start(create)
        except BaseException:
            connection.close()
            raise
        return store

    @contextmanager
    def _guarded(self) -> Iterator[None]:
        """Say what a database error means in plain words."""
        try:
            yield
        except sqlite3.Error as problem:
            words = str(problem)
            if "locked" in words or "busy" in words:
                raise HistoryError("The history is busy: another program is writing to it. Try again in a moment.") from problem
            if "not a database" in words:
                raise HistoryError("%s is not a history database (%s)." % (DATABASE, words)) from problem
            raise HistoryError("The history database could not be used (%s)." % words) from problem

    def _start(self, create: bool) -> None:
        """Set how the connection writes (every commit is on disk when it returns), and make the database when it is new."""
        sections = schema_sections()
        for statement in statements(sections[PRAGMAS_SECTION]):
            self._connection.execute(statement)
        if not create:
            return
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            if not objects_of(self._connection):
                for statement in statements(sections[TABLES_SECTION] + "\n" + sections[TRIGGERS_SECTION]):
                    self._connection.execute(statement)
            self._connection.execute("COMMIT")
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise

    @contextmanager
    def writing(self) -> Iterator[None]:
        with self._guarded():
            self._connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            with self._guarded():
                self._connection.execute("COMMIT")
        except BaseException:
            if self._connection.in_transaction:
                self._connection.execute("ROLLBACK")
            raise

    def _one(self, query: str, values: Tuple[Any, ...] = ()) -> Optional[Row]:
        with self._guarded():
            found = self._connection.execute(query, values).fetchone()
        return Row(*found) if found is not None else None

    def tail(self) -> Optional[Row]:
        return self._one(SELECT + " ORDER BY seq DESC LIMIT 1")

    def latest(self, table_name: str, record_key: str) -> Optional[Row]:
        return self._one(SELECT + " WHERE table_name = ? AND record_key = ? ORDER BY seq DESC LIMIT 1", (table_name, record_key))

    def append(self, row: Row) -> None:
        with self._guarded():
            self._connection.execute(
                "INSERT INTO history (seq, table_name, record_key, recorded_at, source, body, prev_hash, hash, replaces) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", dataclasses.astuple(row))

    def rows(self, first: int = 1, last: Optional[int] = None) -> Iterator[Row]:
        query, values = SELECT + " WHERE seq >= ?", [first]
        if last is not None:
            query, values = query + " AND seq <= ?", values + [last]
        with self._guarded():
            for found in self._connection.execute(query + " ORDER BY seq", values):
                yield Row(*found)

    def counts(self) -> Dict[str, int]:
        with self._guarded():
            return dict(self._connection.execute("SELECT table_name, COUNT(*) FROM history GROUP BY table_name").fetchall())

    def newest(self, count: int, skip: int = 0) -> List[Row]:
        if count < 0 or skip < 0:      # SQLite reads a negative LIMIT as no limit at all
            raise ValueError("count and skip are not below 0: %d, %d." % (count, skip))
        with self._guarded():
            return [Row(*found) for found in self._connection.execute(SELECT + " ORDER BY seq DESC LIMIT ? OFFSET ?", (count, skip))]

    def schema_problems(self) -> List[str]:
        with self._guarded():
            live = objects_of(self._connection)
        made = made_objects()
        problems = ["The %s %s is missing." % key if key not in live else "The %s %s is not as the program made it." % key
                    for key in sorted(made) if live.get(key) != made[key]]
        return problems + ["The database has a %s %s that the program did not make." % key for key in sorted(live) if key not in made]

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SqliteStore":
        return self

    def __exit__(self, *unused: Any) -> None:
        self.close()


def open_store(folder: Path, create: bool = True, read_only: bool = False) -> SqliteStore:
    """The history in `folder`, as a store. The one place that picks the database: a firm's own database is chosen here."""
    return SqliteStore.open(folder, create, read_only)


# ---- where it lives --------------------------------------------------------------------------------------------------
def history_folder(root: Any) -> Path:
    """The folder the history lives in: `history/` under the repo's root, or the folder config/history.json says (a relative one is taken
    from the root). A settings file that is there and cannot be used is never read as the default: HistoryError."""
    root = Path(root)
    path = root / "config" / CONFIG_FILE
    if not path.is_file():
        return root / DEFAULT_FOLDER
    try:
        document = parse_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise HistoryError("config/%s cannot be read (%s), so the history was not touched." % (CONFIG_FILE, problem)) from problem
    folder = document.get("folder") if isinstance(document, dict) else None
    if not isinstance(folder, str) or not folder.strip():
        raise HistoryError('config/%s must say where the history lives, like {"folder": "history"}, so the history was not touched.' % CONFIG_FILE)
    chosen = Path(folder.strip())
    return chosen if chosen.is_absolute() else root / chosen


# ---- the one writer --------------------------------------------------------------------------------------------------
def add(store: Store, record: Record, recorded_at: str) -> bool:
    """Add a record to the history when the history does not hold it as it is now. A record that is there with other text is added as a
    new row that replaces the newest one. Returns whether a row was added. Only inside `store.writing()`."""
    body = canonical(record.body)
    earlier = store.latest(record.table, record.key)
    if earlier is not None and earlier.body == body:
        return False
    store.append(link(store.tail(), record.table, record.key, recorded_at, record.source, body, earlier.seq if earlier else 0))
    return True


def held_body(store: Store, table_name: str, record_key: str) -> Optional[Dict[str, Any]]:
    """The body of the newest row of a record as a dict, or None when the history holds none (or its text is not a record: `verify` says so)."""
    row = store.latest(table_name, record_key)
    try:
        body = parse_json(row.body) if row is not None else None
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def sync(root: Any, now: Optional[datetime] = None) -> Synced:
    """Add to the history every record of the repo at `root` that it does not hold as it is. Running it again adds nothing. Raises
    HistoryError (NotIntact when the database is not as the program made it) and then adds nothing."""
    root = Path(root)
    recorded_at = iso_z(now or datetime.now(timezone.utc))
    with open_store(history_folder(root)) as store, store.writing():
        broken = store.schema_problems()
        if broken:
            raise NotIntact("The history database is not as the program made it, so nothing was added. %s Run `python3 -m premarket "
                            "history verify`." % broken[0])
        last = store.tail()
        if last is not None and last.hash != row_hash(last):
            raise NotIntact("The last row of the history was changed after it was written, so nothing was added. Run `python3 -m "
                            "premarket history verify`.")
        records, problems = collect(root, lambda table, key: held_body(store, table, key))
        added: Dict[str, int] = {}
        for record in records:
            if add(store, record, recorded_at):
                added[record.table] = added.get(record.table, 0) + 1
        tail = store.tail()
    return Synced(added, tail.seq if tail is not None else 0, tuple(problems))


# ---- the sealed files ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SealedFile:
    first: int
    last: int
    path: Path


def sealed_files(folder: Path) -> Tuple[List[SealedFile], List[str]]:
    """The sealed files in the history's folder, by the row they start at, and a sentence for each file there that is not one."""
    place = folder / SEALED
    found: List[SealedFile] = []
    stray: List[str] = []
    try:
        entries = sorted(place.iterdir()) if place.is_dir() else []
    except OSError as problem:
        return [], ["The sealed folder %s cannot be listed (%s)." % (place, problem)]
    for entry in entries:
        named = SEALED_NAME.fullmatch(entry.name)
        if named:
            found.append(SealedFile(int(named.group(1)), int(named.group(2)), entry))
        elif not entry.name.startswith(TEMPORARY):
            stray.append("The sealed folder holds %s, which is not a sealed file." % entry.name)
    return sorted(found, key=lambda sealed: sealed.first), stray


def read_sealed(path: Path) -> Tuple[List[Row], Optional[Dict[str, Any]], Optional[str]]:
    """(the rows, the seal line, None) of a sealed file, or ([], None, what is wrong with it, as the end of a sentence)."""
    try:
        documents = [parse_json(line) for line in path.read_text(encoding="ascii").splitlines()]
    except (OSError, ValueError) as problem:
        return [], None, "cannot be read (%s)." % problem
    if not documents or not isinstance(documents[-1], dict) or not isinstance(documents[-1].get("seal"), dict):
        return [], None, "has no seal line at its end."
    try:
        return [Row(**document) for document in documents[:-1]], documents[-1]["seal"], None
    except TypeError:
        return [], None, "holds a line that is not a row."


def seal_problems(store: Store, folder: Path, database_rows: int) -> Tuple[List[str], int, int]:
    """(sentences for what is wrong with the sealed files, how many rows they seal, how many files): each file's own chain, the seal line at
    its end, that the files run on from row 1 without a gap, and that every row of them is the row the database holds. `database_rows` is
    how many rows the database holds: the number of its last row."""
    files, problems = sealed_files(folder)
    sealed, expected, previous = 0, 1, GENESIS
    for sealed_file in files:
        name = sealed_file.path.name
        if sealed_file.first != expected:
            problems.append("The %s starts at row %d, but row %d should come next: rows %d to %d are in no sealed file." % (
                "first sealed file" if expected == 1 else "sealed file " + name, sealed_file.first, expected, expected, sealed_file.first - 1))
            break
        rows, line, wrong = read_sealed(sealed_file.path)
        if wrong:
            problems.append("The sealed file %s %s" % (name, wrong))
            break
        whole, broken = walk(rows, sealed_file.first, previous, None)
        if broken or not rows or rows[-1].seq != sealed_file.last or line != seal_line(rows, line):
            problems.append("The sealed file %s is not whole: %s" % (name, broken or "its rows or its seal line are not what its name says."))
            break
        if sealed + len(rows) > database_rows:
            problems.append("The database holds %s, but the sealed files hold %d." % (plural(database_rows, "row"), sealed + len(rows)))
            break
        for sealed_row, live_row in zip_longest(rows, store.rows(sealed_file.first, sealed_file.last)):
            if sealed_row != live_row:
                problems.append("Sealed file %s: row %d differs from the row in the database (it was changed or removed there after it was "
                                "sealed)." % (name, (sealed_row or live_row).seq))
                return problems, sealed, len(files)
        sealed, expected, previous = sealed + len(rows), sealed_file.last + 1, rows[-1].hash
    return problems, sealed, len(files)


def seal_line(rows: List[Row], line: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The seal line these rows should have: the rows, the first and last, and the hash of the last row, which is the chain's hash so
    far. `sealed_at` is kept as the file says it."""
    return {"first_seq": rows[0].seq, "last_seq": rows[-1].seq, "rows": len(rows), "chain_hash": rows[-1].hash,
            "sealed_at": (line or {}).get("sealed_at")} if rows else {}


# ---- verify and seal -------------------------------------------------------------------------------------------------
def check(store: Store, folder: Path) -> Verdict:
    """Everything `verify` checks, on an open store: the tables and triggers, the chain from the first row to the last, and the sealed files."""
    problems = store.schema_problems()
    whole, broken = walk(store.rows(), 1, GENESIS, {})
    if broken:
        problems.append(broken)
    last = store.tail()
    sealed_problems, sealed_rows, files = seal_problems(store, folder, last.seq if last is not None else 0)
    return Verdict(whole, tuple(problems + sealed_problems), sealed_rows, files)


def verdict_sentence(verdict: Verdict) -> str:
    """The one sentence for what a check found: "History intact: 1085 rows.", or the first thing that is wrong (it names the row), and how
    many more were found when there are others."""
    if not verdict.problems:
        return "History intact: %s." % plural(verdict.rows, "row")
    others = len(verdict.problems) - 1
    if not others:
        return verdict.problems[0]
    return "%s Also found: %s. Run `python3 -m premarket history verify` for all of them." % (verdict.problems[0], plural(others, "more problem"))


def verify(root: Any) -> Verdict:
    """Check the history of the repo at `root` whole. Raises NoHistory when there is no database and no sealed file, and HistoryError for a
    settings file that cannot be used. A database that cannot be read, or is gone while sealed files remain, is a verdict with its problem."""
    folder = history_folder(root)
    files, _ = sealed_files(folder)
    if not (folder / DATABASE).is_file():
        if not files:
            raise NoHistory("There is no history yet: %s does not exist. `python3 -m premarket history sync` makes it." % (folder / DATABASE))
        return Verdict(0, ("%s is missing, but the sealed files cover %s. The history was removed or moved." % (
            DATABASE, plural(files[-1].last, "row")),))
    try:
        with open_store(folder, create=False, read_only=True) as store:
            return check(store, folder)
    except HistoryError as problem:
        return Verdict(0, (str(problem),))


def seal(root: Any, now: Optional[datetime] = None) -> Sealed:
    """Write the rows added since the last seal to a new file, <folder>/sealed/<first>-<last>.jsonl: one line for each row, as JSON, and a
    last line that carries the chain hash. An existing file is never replaced. A history that is not intact is not sealed (NotIntact),
    and nothing new to seal is Sealed(None, 0, 0, 0)."""
    folder = history_folder(root)
    sealed_at = iso_z(now or datetime.now(timezone.utc))
    with open_store(folder, create=False) as store, store.writing():
        verdict = check(store, folder)
        if verdict.problems:
            raise NotIntact("The history is not intact, so nothing was sealed. %s" % verdict.problems[0])
        rows = list(store.rows(first=verdict.sealed_rows + 1))
        if not rows:
            return Sealed(None, 0, 0, 0)
        line = seal_line(rows, {"sealed_at": sealed_at})
        text = "".join(canonical(dataclasses.asdict(row)) + "\n" for row in rows) + canonical({"seal": line}) + "\n"
        path = folder / SEALED / ("%010d-%010d.jsonl" % (rows[0].seq, rows[-1].seq))
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_new(path, text)
        except FileExistsError as problem:
            raise HistoryError("The sealed file %s is already there and is never overwritten, so nothing was sealed." % path.name) from problem
        except OSError as problem:
            raise HistoryError("The sealed file %s could not be written (%s), so nothing was sealed." % (path.name, problem)) from problem
    return Sealed(path, rows[0].seq, rows[-1].seq, len(rows))


# ---- the commands ----------------------------------------------------------------------------------------------------
def shown(path: Path, root: Path) -> str:
    """A path from the repo's root when it lies under it, else as it is."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def command_sync(root: Path) -> int:
    try:
        result = sync(root)
    except HistoryError as problem:
        complain(str(problem))
        return 1 if isinstance(problem, NotIntact) else 2
    if result.added:
        counts = ", ".join("%s %d" % (table.replace("_", " "), result.added[table]) for table in TABLES if table in result.added)
        say("Added %s to the history (%s). It now holds %s." % (plural(sum(result.added.values()), "row"), counts, plural(result.total, "row")))
    else:
        say("Nothing new to add. The history holds %s." % plural(result.total, "row"))
    for problem in result.problems:
        complain("Not everything could be read: %s" % problem)
    return 1 if result.problems else 0


def command_verify(root: Path) -> int:
    try:
        verdict = verify(root)
    except HistoryError as problem:
        complain(str(problem))
        return 1
    if verdict.problems:
        complain("History is not intact.")
        for problem in verdict.problems:
            complain("  - " + problem)
        return 1
    say(verdict_sentence(verdict))
    if verdict.sealed_files:
        say("Sealed: %s in %s." % (plural(verdict.sealed_rows, "row"), plural(verdict.sealed_files, "file")))
    return 0


def command_seal(root: Path) -> int:
    try:
        sealed = seal(root)
    except HistoryError as problem:
        complain(str(problem))
        return 1 if isinstance(problem, NotIntact) else 2
    if sealed.path is None:
        say("Nothing new to seal.")
    else:
        say("Sealed rows %d to %d (%s) in %s. The file is never changed: copy it to write-once storage." % (
            sealed.first, sealed.last, plural(sealed.rows, "row"), shown(sealed.path, root)))
    return 0


def command_history(args: Any) -> int:
    """history sync | verify | seal. sync and seal return 0 when done, 1 when done with something a person must look at (a file that could not be
    read, a history that is not intact) and 2 when they could not start. verify returns 0 when the history is intact and 1 when it is not."""
    root = Path(args.root)
    return {"sync": command_sync, "verify": command_verify, "seal": command_seal}[args.action](root)


# ---- the end of a command that wrote ---------------------------------------------------------------------------------
def repo_of(folder: Any, name: str) -> Optional[Path]:
    """The repo a folder called `name` (runs or config) belongs to, which is its parent. None when it is called something else: a results
    folder of its own is not a repo's, and nothing is synced from it."""
    folder = Path(folder).resolve()
    return folder.parent if folder.name == name else None


NOT_UPDATED = "The history was not updated: %s Run `python3 -m premarket history sync` when that is put right."
NOT_WHOLE = "The history could not take in everything: %s"


@dataclass(frozen=True)
class SyncOutcome:
    """What `sync_safely` did. `updated` says whether the sync went through (a file it could not read does not stop that), `synced` is what
    it did (None when it did not go through) and `sentences` are what to say about it, in plain words, one for each thing that went wrong:
    () when nothing did."""
    updated: bool
    synced: Optional[Synced]
    sentences: Tuple[str, ...]


def sync_safely(root: Any, now: Optional[datetime] = None) -> SyncOutcome:
    """`sync` for the end of a command, a scheduled job or the App: whatever goes wrong becomes a sentence in the outcome, and nothing is
    raised (a person stopping the program with Ctrl+C is not caught). The files are the record that was made and the next sync catches up,
    so a caller goes on with its own work and says the sentences."""
    try:
        result = sync(root, now)
    except HistoryError as problem:
        return SyncOutcome(False, None, (NOT_UPDATED % problem,))
    except Exception as problem:  # noqa: BLE001 - whatever else fails, the caller's own result stands
        return SyncOutcome(False, None, (NOT_UPDATED % ("%s: %s." % (type(problem).__name__, problem)),))
    return SyncOutcome(True, result, tuple(NOT_WHOLE % problem for problem in result.problems))


def catch_up(code: int, runs: Any = None, config: Any = None) -> int:
    """For the end of a command that wrote under runs/ (give `runs`, the folder) or in config/ (give `config`, a file in it): add what it
    wrote to the repo's history, and give back the command's own exit code. A command that could not do its work (exit code 2) adds
    nothing. A history that cannot be updated is a line on stderr (the sentences of `sync_safely`) and never changes the exit code: the
    files are the record that was made, and the next sync catches up."""
    if code not in (0, 1):
        return code
    root = repo_of(runs, "runs") if runs is not None else repo_of(Path(config).resolve().parent, "config")
    if root is None:
        return code
    for sentence in sync_safely(root).sentences:
        complain(sentence)
    return code
