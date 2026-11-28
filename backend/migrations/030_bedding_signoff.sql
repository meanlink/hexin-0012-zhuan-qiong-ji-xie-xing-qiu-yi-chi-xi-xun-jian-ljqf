CREATE TABLE gear_assessment (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sweep_id bigint NOT NULL REFERENCES gear_sweep(id),
    edit_revision integer NOT NULL CHECK (edit_revision > 0),
    label text NOT NULL CHECK (label IN ('ready', 'monitor', 'adjust')),
    features jsonb NOT NULL,
    diagnostics jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (sweep_id, edit_revision)
);

CREATE TABLE bedding_handover (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pair_id bigint NOT NULL UNIQUE REFERENCES gear_pair(id),
    assessment_id bigint NOT NULL UNIQUE REFERENCES gear_assessment(id),
    reviewer text NOT NULL,
    reference_note text NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now()
);
