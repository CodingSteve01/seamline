# Testing

- **Red first**: write the test, watch it fail for the right reason (read the message), then make it pass.
- **Where**: `tests/unit` for domain and adapters with plain values and `tmp_path`; `tests/architecture` for
  contracts; `tests/scripts` for the gate scripts.
- **Names say the behaviour**: `test_a_missing_file_exits_with_2`, not `test_cli_2`.
- **No mocks for the domain**: it is pure, call it. Adapters are tested against real temporary files or a real
  temporary git repository, not against mocks of the standard library.
- **One reason to fail**: one behaviour per test; parametrise variations.

```bash
uv run pytest                      # all
uv run pytest tests/unit -k words  # focused
uv run pytest --cov                # with the coverage floor
```
