-- The history database, in plain SQL. premarket/ledger/history.py reads this file; it is also the file to give the firm's database team.
--
-- One table holds every row of the history. A row is added and never changed or removed. Each row carries `hash`, the sha256 of its own
-- fields and of `prev_hash`, the `hash` of the row before it, so a changed or removed row breaks the chain. The program works the hash
-- out from canonical JSON (keys sorted, no spaces, every character outside plain ASCII written as an escape), never the database, so
-- the rows move to any database unchanged and verify the same way.
--
--   seq          1, 2, 3 ... with no gap: the order the rows were added in
--   table_name   which kind of record this is: read_receipts, runs, flags, drafts, decisions, agent_runs, agent_steps, desk_log,
--                open_issues, feedback_cases, skill_versions or limit_changes
--   record_key   the stable name of the record in its source. A record that is only ever added is named by what it says
--   recorded_at  when the row was added, UTC
--   source       where it came from: the file, then :line for a line of a log or #id for a record in a file (a flag: #<its item as kept: the
--                check and the sha256 of its id>)
--   body         the record, as canonical JSON text. Its fields are the columns of the owner's data tables (see the views below). It holds who,
--                what, when and where (the file and the line), and the sha256 of what a check used: never a value of the client's files, and
--                never text that may quote one. Such text is kept as `<name>_sha256`, the sha256 of what it said. A row of a table that holds
--                `"shape": 2` is written under that rule; a row without it is older, may hold values, and is never rewritten
--   prev_hash    the hash of the row before, and 64 zeros for the first row
--   hash         the sha256 of this row's other eight fields as canonical JSON
--   replaces     the seq of the earlier version of the same record when a run rewrote it, else 0
--
-- The file has three sections. The first is plain SQL for Postgres, SQL Server or Oracle: TEXT and INTEGER only. In the firm's own
-- database give table_name and record_key a VARCHAR type (they sit in the UNIQUE constraint) and body a long text type. The other two
-- sections are SQLite only. Another database keeps the same promises another way: the app's account may INSERT and SELECT, and
-- nothing else.

-- section: tables (portable)
CREATE TABLE history (
    seq          INTEGER NOT NULL PRIMARY KEY,
    table_name   TEXT    NOT NULL,
    record_key   TEXT    NOT NULL,
    recorded_at  TEXT    NOT NULL,
    source       TEXT    NOT NULL,
    body         TEXT    NOT NULL,
    prev_hash    TEXT    NOT NULL,
    hash         TEXT    NOT NULL,
    replaces     INTEGER NOT NULL,
    CHECK (seq > 0),
    CHECK (replaces >= 0 AND replaces < seq),
    UNIQUE (table_name, record_key, replaces)
);

-- section: pragmas (SQLite only)
PRAGMA synchronous = FULL;
PRAGMA journal_mode = DELETE;

-- section: triggers and views (SQLite only)
CREATE TRIGGER history_refuses_update BEFORE UPDATE ON history
BEGIN
    SELECT RAISE(ABORT, 'The history only takes new rows: a row is never changed.');
END;

CREATE TRIGGER history_refuses_delete BEFORE DELETE ON history
BEGIN
    SELECT RAISE(ABORT, 'The history only takes new rows: a row is never removed.');
END;

-- INSERT OR REPLACE would delete the row it replaces without the delete trigger firing, so an insert that would take the place of a row
-- is refused before it is tried.
CREATE TRIGGER history_refuses_overwrite BEFORE INSERT ON history
WHEN EXISTS (SELECT 1 FROM history
             WHERE seq = NEW.seq OR (table_name = NEW.table_name AND record_key = NEW.record_key AND replaces = NEW.replaces))
BEGIN
    SELECT RAISE(ABORT, 'The history only takes new rows: a row is never written over.');
END;

-- The owner's data tables, one view each, read by their plain columns. Every row of every version is there: `replaces` says which row a
-- later version stands in for. These are for reading. The chain and the sealed files do not depend on them.
CREATE VIEW read_receipts AS
SELECT seq, replaces, recorded_at,
       json_extract(body, '$.day') AS day, json_extract(body, '$.run') AS run, json_extract(body, '$.file') AS file,
       json_extract(body, '$.rows') AS rows, json_extract(body, '$.fingerprint') AS fingerprint,
       json_extract(body, '$.read_at') AS read_at, json_extract(body, '$.as_of') AS as_of
FROM history WHERE table_name = 'read_receipts';

CREATE VIEW runs AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.run') AS run, json_extract(body, '$.phase') AS phase,
       json_extract(body, '$.at') AS judged_at, json_extract(body, '$.clock_utc') AS as_of,
       json_extract(body, '$.started_at') AS started_at, json_extract(body, '$.finished_at') AS finished_at,
       json_extract(body, '$.settings_fingerprint') AS settings_fingerprint, json_extract(body, '$.rules_version') AS rules_version
FROM history WHERE table_name = 'runs';

-- `file`, `line` and `row_sha256` are the first row the item cites: the sha256 of that row's text as the input file has it. The cites are in the body.
-- `item_id` is the item as the history keeps it: its check and the sha256 of its id (`3:<64 hex>`), never the id, which is a cell of the client's
-- file. `decisions.subject` of an explanation and `open_issues.item_ids` hold the same text, so the views join on it. A row written before the
-- item was kept so holds the id as the file had it and is never rewritten.
CREATE VIEW flags AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.run') AS run, json_extract(body, '$.check') AS check_id,
       json_extract(body, '$.check_name') AS check_name, json_extract(body, '$.item_id') AS item_id,
       json_extract(body, '$.state') AS state, json_extract(body, '$.rule') AS rule,
       json_extract(body, '$.cites[0].file') AS file, json_extract(body, '$.cites[0].line') AS line,
       json_extract(body, '$.cites[0].sha256') AS row_sha256, json_extract(body, '$.owner') AS owner,
       json_extract(body, '$.limit_used') AS limit_used, json_extract(body, '$.limit_source') AS limit_source
FROM history WHERE table_name = 'flags';

CREATE VIEW drafts AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.run') AS run, json_extract(body, '$.owner') AS owner,
       json_extract(body, '$.name') AS name, json_extract(body, '$.sha256') AS sha256, json_extract(body, '$.length') AS length
FROM history WHERE table_name = 'drafts';

CREATE VIEW decisions AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.kind') AS kind, json_extract(body, '$.decision') AS decision,
       json_extract(body, '$.subject') AS subject, json_extract(body, '$.who') AS who, json_extract(body, '$.role') AS role,
       json_extract(body, '$.at') AS decided_at, json_extract(body, '$.seal') AS seal,
       json_extract(body, '$.record.note_sha256') AS note_sha256
FROM history WHERE table_name = 'decisions';

CREATE VIEW agent_runs AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.mode') AS mode, json_extract(body, '$.runtime') AS runtime,
       json_extract(body, '$.started_at') AS started_at, json_extract(body, '$.finished_at') AS finished_at,
       json_extract(body, '$.outcome') AS outcome, json_extract(body, '$.session_id') AS session_id,
       json_extract(body, '$.turns') AS turns, json_extract(body, '$.cost_usd') AS cost_usd,
       json_extract(body, '$.models') AS models, json_extract(body, '$.settings_fingerprint') AS settings_fingerprint,
       json_extract(body, '$.skills') AS skills, json_extract(body, '$.note_sha256') AS note_sha256
FROM history WHERE table_name = 'agent_runs';

CREATE VIEW agent_steps AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.ts') AS ts, json_extract(body, '$.session') AS session, json_extract(body, '$.tool') AS tool,
       json_extract(body, '$.path') AS path, json_extract(body, '$.blocked') AS blocked, json_extract(body, '$.agent') AS agent,
       json_extract(body, '$.summary_sha256') AS summary_sha256, json_extract(body, '$.reason_sha256') AS reason_sha256
FROM history WHERE table_name = 'agent_steps';

CREATE VIEW desk_log AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.ts') AS ts, json_extract(body, '$.source') AS origin, json_extract(body, '$.actor') AS actor,
       json_extract(body, '$.kind') AS kind, json_extract(body, '$.text_sha256') AS text_sha256,
       json_extract(body, '$.detail_sha256') AS detail_sha256, json_extract(body, '$.blocked') AS blocked, json_extract(body, '$.day') AS day
FROM history WHERE table_name = 'desk_log';

CREATE VIEW open_issues AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.day') AS day, json_extract(body, '$.issue_id') AS issue_id, json_extract(body, '$.item_ids') AS item_ids,
       json_extract(body, '$.text_sha256') AS text_sha256, json_extract(body, '$.opened_on') AS opened_on,
       json_extract(body, '$.recheck_before') AS recheck_before, json_extract(body, '$.approved_by') AS approved_by,
       json_extract(body, '$.approved_at') AS approved_at
FROM history WHERE table_name = 'open_issues';

-- The receipt of each notes file. The last six columns are empty unless a person turns on the full text of the notes
-- (KEEP_FEEDBACK_TEXT in premarket/ledger/sources.py, which says why it is off).
CREATE VIEW feedback_cases AS
SELECT seq, replaces, recorded_at,
       json_extract(body, '$.day') AS day, json_extract(body, '$.kind') AS kind, json_extract(body, '$.file') AS file,
       json_extract(body, '$.notes') AS notes, json_extract(body, '$.sha256') AS sha256,
       json_extract(body, '$.id') AS note_id, json_extract(body, '$.about.kind') AS about_kind,
       json_extract(body, '$.about.id') AS about_id, json_extract(body, '$.text') AS text, json_extract(body, '$.by') AS who,
       json_extract(body, '$.role') AS role, json_extract(body, '$.at') AS at
FROM history WHERE table_name = 'feedback_cases';

CREATE VIEW skill_versions AS
SELECT seq, replaces, recorded_at,
       json_extract(body, '$.skill') AS skill, json_extract(body, '$.version') AS version, json_extract(body, '$.previous') AS previous,
       json_extract(body, '$.because_of') AS because_of, json_extract(body, '$.tests.passed') AS tests_passed,
       json_extract(body, '$.tests.summary') AS tests_summary, json_extract(body, '$.accepted_by') AS accepted_by,
       json_extract(body, '$.role') AS role, json_extract(body, '$.at') AS at
FROM history WHERE table_name = 'skill_versions';

CREATE VIEW limit_changes AS
SELECT seq, replaces, recorded_at, json_extract(body, '$.shape') AS shape,
       json_extract(body, '$.setting') AS setting, json_extract(body, '$.value') AS value, json_extract(body, '$.set_by') AS set_by,
       json_extract(body, '$.set_at') AS set_at, json_extract(body, '$.why_sha256') AS why_sha256, json_extract(body, '$.file') AS file
FROM history WHERE table_name = 'limit_changes';
