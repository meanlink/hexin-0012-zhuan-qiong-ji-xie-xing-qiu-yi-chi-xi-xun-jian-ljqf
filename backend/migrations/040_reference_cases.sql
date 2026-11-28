CREATE TABLE gear_reference_case (
    reference_code text PRIMARY KEY,
    grade text NOT NULL,
    bench_backlash double precision NOT NULL CHECK (bench_backlash > 0),
    rated_backlash double precision NOT NULL CHECK (rated_backlash > 0),
    repeat_spread double precision NOT NULL CHECK (repeat_spread >= 0),
    reference_label text NOT NULL CHECK (reference_label IN ('ready', 'monitor', 'adjust')),
    specimen_group smallint NOT NULL CHECK (specimen_group > 0)
);
