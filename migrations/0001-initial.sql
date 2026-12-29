-- migrations/0001-initial.sql
-- Initializes ./agents/context.db (schema v1)
-- Run: sqlite3 ./agents/context.db < migrations/0001-initial.sql

-- Set connection and concurrency pragmas before BEGIN
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;

BEGIN;

CREATE TABLE IF NOT EXISTS Agent_Task (
    -- Auto-increment queue IDs; next run takes highest 'pending' queue
    queue_identifier INTEGER PRIMARY KEY,

    -- Lifecycle: 'pending' (queued), 'blocked' (parked), 'done' (verified complete)
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'blocked', 'done')),

    -- Queue scans load this one-line core-problem title
    summary TEXT NOT NULL CHECK (length(trim(summary)) > 0),

    -- Separate FTS5 search terms with spaces: aliases, paths, symbols, or error codes
    keywords TEXT NOT NULL DEFAULT '',

    -- Plan: full context, scope, and key constraints
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),

    -- Solution-Focused: first small, concrete, observable sign of resolution
    completion_signal TEXT NOT NULL CHECK (length(trim(completion_signal)) > 0),

    -- [Required when done] Socratic Assumptions: what you assumed and how you verified it
    assumption_verification TEXT,

    -- [Required when done] Socratic Evidence: concrete facts and tool output support completion; include contradicting caveats
    verification_evidence TEXT,

    -- [Required when done] Self-Distancing: flaw, edge case, or blind spot a strict outside reviewer would flag
    outside_critique TEXT,

    -- [Required when done] Metacognitive Evaluation: what this attempt taught and one adjustment next time
    lesson_adjustment TEXT,

    -- [Required when blocked] Gap-Checking: what information, permission, or feedback is missing now
    missing_information TEXT,

    -- [Required when blocked] Strategic Pivot: concrete alternatives or tools to try rather than repeat the stuck habit
    next_strategies TEXT,

    -- UTC timestamp of creation or last state change; agent_task_touch_updated_at refreshes it
    update_time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (
        status != 'done' OR (
            length(trim(coalesce(assumption_verification, ''))) > 0 AND
            length(trim(coalesce(verification_evidence, '')))   > 0 AND
            length(trim(coalesce(outside_critique, '')))        > 0 AND
            length(trim(coalesce(lesson_adjustment, '')))       > 0
        )
    ),
    CHECK (
        status != 'blocked' OR (
            length(trim(coalesce(missing_information, ''))) > 0 AND
            length(trim(coalesce(next_strategies, '')))     > 0
        )
    )
);

-- Fast LIFO wake-up on highest pending queue; recent-lessons lookup
CREATE INDEX IF NOT EXISTS idx_agent_task_status_queue
    ON Agent_Task (status, queue_identifier DESC);

CREATE INDEX IF NOT EXISTS idx_agent_task_status_updated
    ON Agent_Task (status, update_time DESC);

-- Trigger refreshes updated_at without recursion or redundant FTS5 rewrites
CREATE TRIGGER IF NOT EXISTS agent_task_touch_updated_at
AFTER UPDATE OF
    status, summary, keywords, body, completion_signal,
    assumption_verification, verification_evidence, outside_critique,
    lesson_adjustment, missing_information, next_strategies
ON Agent_Task
WHEN new.update_time = old.update_time
BEGIN
    UPDATE Agent_Task
    SET update_time = CURRENT_TIMESTAMP
    WHERE queue_identifier = new.queue_identifier;
END;

-- External-content FTS5 index across task and reflection fields
-- bm25() weights: 0 summary, 1 keywords, 2 body, 3 done_signal, 4 assumptions_tested,
-- 5 verified_facts, 6 outside_critique, 7 lesson_and_next, 8 missing_info, 9 next_strategies
CREATE VIRTUAL TABLE IF NOT EXISTS Agent_Task_FTS USING fts5(
    summary,
    keywords,
    body,
    completion_signal,
    assumption_verification,
    verification_evidence,
    outside_critique,
    lesson_adjustment,
    missing_information,
    next_strategies,
    content='Agent_Task',
    content_rowid='queue_identifier',
    tokenize='porter unicode61'
);

-- FTS5 sync triggers cover indexed columns; status/updated_at edits skip re-indexing
CREATE TRIGGER IF NOT EXISTS agent_task_ai
AFTER INSERT ON Agent_Task
BEGIN
    INSERT INTO Agent_Task_FTS(
        rowid, summary, keywords, body, completion_signal,
        assumption_verification, verification_evidence, outside_critique,
        lesson_adjustment, missing_information, next_strategies
    )
    VALUES (
        new.queue_identifier, new.summary, new.keywords, new.body, new.completion_signal,
        new.assumption_verification, new.verification_evidence, new.outside_critique,
        new.lesson_adjustment, new.missing_information, new.next_strategies
    );
END;

CREATE TRIGGER IF NOT EXISTS agent_task_ad
AFTER DELETE ON Agent_Task
BEGIN
    INSERT INTO Agent_Task_FTS(
        Agent_Task_FTS, rowid, summary, keywords, body, completion_signal,
        assumption_verification, verification_evidence, outside_critique,
        lesson_adjustment, missing_information, next_strategies
    )
    VALUES (
        'delete', old.queue_identifier, old.summary, old.keywords, old.body, old.completion_signal,
        old.assumption_verification, old.verification_evidence, old.outside_critique,
        old.lesson_adjustment, old.missing_information, old.next_strategies
    );
END;

CREATE TRIGGER IF NOT EXISTS agent_task_au
AFTER UPDATE OF
    summary, keywords, body, completion_signal,
    assumption_verification, verification_evidence, outside_critique,
    lesson_adjustment, missing_information, next_strategies
ON Agent_Task
BEGIN
    INSERT INTO Agent_Task_FTS(
        Agent_Task_FTS, rowid, summary, keywords, body, completion_signal,
        assumption_verification, verification_evidence, outside_critique,
        lesson_adjustment, missing_information, next_strategies
    )
    VALUES (
        'delete', old.queue_identifier, old.summary, old.keywords, old.body, old.completion_signal,
        old.assumption_verification, old.verification_evidence, old.outside_critique,
        old.lesson_adjustment, old.missing_information, old.next_strategies
    );
    INSERT INTO Agent_Task_FTS(
        rowid, summary, keywords, body, completion_signal,
        assumption_verification, verification_evidence, outside_critique,
        lesson_adjustment, missing_information, next_strategies
    )
    VALUES (
        new.queue_identifier, new.summary, new.keywords, new.body, new.completion_signal,
        new.assumption_verification, new.verification_evidence, new.outside_critique,
        new.lesson_adjustment, new.missing_information, new.next_strategies
    );
END;

PRAGMA user_version = 1;

COMMIT;
