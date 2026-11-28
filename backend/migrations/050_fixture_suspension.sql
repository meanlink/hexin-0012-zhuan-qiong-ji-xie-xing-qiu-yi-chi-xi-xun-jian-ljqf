-- 额定空程夹具复核：以正常夹具作对照，同一齿对在调隙前各测一次。
-- 停用状态挂在夹具上，因此对所有工位同时生效；cycle 记录复核代次，
-- 停用与恢复各推进一次，恢复后从新代次从头计数。
CREATE TABLE backlash_fixture (
    code text PRIMARY KEY,
    kind text NOT NULL CHECK (kind IN ('reference', 'suspect')),
    state text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'suspended')),
    cycle integer NOT NULL DEFAULT 1 CHECK (cycle >= 1),
    suspended_at timestamptz,
    restored_at timestamptz,
    installed_at timestamptz NOT NULL DEFAULT now(),
    -- 正常（对照）夹具是判据基准，任何时候都不允许被停用。
    CHECK (kind = 'suspect' OR state = 'active'),
    CHECK (state = 'suspended' OR suspended_at IS NULL)
);

ALTER TABLE gear_sweep
    ADD COLUMN IF NOT EXISTS purpose text NOT NULL DEFAULT 'normal'
    CHECK (purpose IN ('normal', 'retest'));
-- A set is "finished" once all eight readings are on the ticket; the later of
-- the two completion times decides which comparison set is the newest.
ALTER TABLE gear_sweep
    ADD COLUMN IF NOT EXISTS completed_at timestamptz;

-- 每副齿对、每台被检夹具只认一组“最近测完”的对照：迟到的旧测次再完整
-- 也只会把自己的行标成 superseded，顶不掉后来测完的那组。
CREATE TABLE fixture_comparison (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_code text NOT NULL REFERENCES backlash_fixture(code),
    reference_fixture text NOT NULL REFERENCES backlash_fixture(code),
    pair_id bigint NOT NULL REFERENCES gear_pair(id),
    suspect_sweep_id bigint NOT NULL UNIQUE REFERENCES gear_sweep(id),
    reference_sweep_id bigint NOT NULL UNIQUE REFERENCES gear_sweep(id),
    measured_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    cycle integer NOT NULL CHECK (cycle >= 1),
    suspect_backlash_mdeg double precision NOT NULL,
    reference_backlash_mdeg double precision NOT NULL,
    deviation_mdeg double precision NOT NULL,
    latest boolean NOT NULL DEFAULT true,
    superseded_by_id bigint REFERENCES fixture_comparison(id),
    outcome text NOT NULL CHECK (
        outcome IN ('recorded', 'superseded', 'suspends_fixture', 'restores_fixture')
    )
);

CREATE UNIQUE INDEX one_latest_comparison_per_pair_fixture
    ON fixture_comparison (pair_id, fixture_code) WHERE latest;
CREATE INDEX fixture_comparison_window
    ON fixture_comparison (fixture_code, cycle) WHERE latest;

CREATE TABLE fixture_event (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_code text NOT NULL REFERENCES backlash_fixture(code),
    event text NOT NULL CHECK (event IN ('suspended', 'restored')),
    cycle integer NOT NULL CHECK (cycle >= 1),
    evidence jsonb NOT NULL,
    comparison_id bigint REFERENCES fixture_comparison(id),
    ticket_id bigint REFERENCES gear_sweep(id),
    happened_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX fixture_event_recent ON fixture_event (fixture_code, id DESC);
