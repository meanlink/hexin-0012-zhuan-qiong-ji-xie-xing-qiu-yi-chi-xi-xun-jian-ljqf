CREATE TABLE gear_sweep (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pair_id bigint NOT NULL REFERENCES gear_pair(id),
    ticket text NOT NULL UNIQUE,
    fixture text NOT NULL,
    operator_name text NOT NULL,
    edit_revision integer NOT NULL DEFAULT 0 CHECK (edit_revision >= 0),
    started_at timestamptz DEFAULT now()
);

CREATE TABLE turn_reading (
    sweep_id bigint NOT NULL REFERENCES gear_sweep(id),
    load_mode text NOT NULL CHECK (load_mode IN ('bench', 'rated')),
    direction text NOT NULL CHECK (direction IN ('forward', 'reverse')),
    repeat_no smallint NOT NULL CHECK (repeat_no BETWEEN 1 AND 2),
    stop_angle_mdeg integer NOT NULL CHECK (stop_angle_mdeg BETWEEN -5000 AND 5000),
    applied_load_mnm integer NOT NULL CHECK (applied_load_mnm >= 0),
    PRIMARY KEY (sweep_id, load_mode, direction, repeat_no)
);
