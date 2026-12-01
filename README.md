# attrs workflow event

Validate one or two synthetic workflow transitions with a frozen, slotted
attrs model. A workflow starts with `queued → running` at sequence 1 and may
end with `running → done` at sequence 2 for the same job. The reducer returns
only the final state and count or a fixed error code. It retains no state.

```python
from workflow import workflow

events = [
    {"job_id": "demo-1", "from_state": "queued", "to_state": "running", "sequence": 1},
    {"job_id": "demo-1", "from_state": "running", "to_state": "done", "sequence": 2},
]
assert workflow(events) == {"state": "done", "count": 2}
```

## Run the tests

With Python 3.11 or later, create and activate a clean virtual environment.
Install the pinned attrs wheel from PyPI, then run the offline tests.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -B -m unittest -v test_workflow
```

The nine tests cover input boundaries, sequence checks, immutability,
redacted errors and repeatable output using synthetic records.

## Upstream dependency

This standalone study uses the public API of [attrs 26.1.0](https://pypi.org/project/attrs/26.1.0/)
and was checked against [upstream commit `7bfc49e9`](https://github.com/python-attrs/attrs/commit/7bfc49e9b22d5ba25b6e429524c3d49fee27cb36).
The dependency is MIT-licensed. See [LICENSE-attrs](LICENSE-attrs) for its
notice.
