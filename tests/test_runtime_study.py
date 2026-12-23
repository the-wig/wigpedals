import csv

import pytest

from runtime_study import benchmark_runtime, write_samples
from wigpedals import generate


def test_runtime_study_records_each_depth_and_writes_csv(tmp_path):
    samples = benchmark_runtime(max_depth=2, repeats=1)
    output = tmp_path / "nested" / "runtime.csv"

    write_samples(samples, output)

    assert [sample.depth for sample in samples] == [0, 1, 2]
    assert [sample.accepted_hexagons for sample in samples] == [
        len(generate(depth)[0]) for depth in range(3)
    ]
    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [int(row["depth"]) for row in rows] == [0, 1, 2]
    assert all(float(row["median_seconds"]) >= 0 for row in rows)


@pytest.mark.parametrize(
    "max_depth, repeats, message",
    [(-1, 1, "max_depth"), (1, 0, "repeats")],
)
def test_runtime_study_rejects_invalid_arguments(max_depth, repeats, message):
    with pytest.raises(ValueError, match=message):
        benchmark_runtime(max_depth, repeats)
