CREATE TABLE drive_stage (
    code text PRIMARY KEY,
    exhibit text NOT NULL,
    gear_grade text NOT NULL,
    rated_load_mnm integer NOT NULL CHECK (rated_load_mnm > 0),
    limit_backlash_mdeg integer NOT NULL CHECK (limit_backlash_mdeg > 0)
);

CREATE TABLE gear_pair (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stage_code text NOT NULL REFERENCES drive_stage(code),
    revision integer NOT NULL CHECK (revision > 0),
    serial text NOT NULL UNIQUE,
    work_note text NOT NULL,
    phase text NOT NULL CHECK (phase IN ('bedding', 'active', 'retired')),
    installed_by text NOT NULL,
    installed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (stage_code, revision)
);

CREATE UNIQUE INDEX stage_one_fitted_pair ON gear_pair(stage_code)
WHERE phase IN ('bedding', 'active');
