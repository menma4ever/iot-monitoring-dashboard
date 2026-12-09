# Automated testing with pytest

## Layout and running
Put tests in `tests/test_*.py`, functions named `test_*`. Run `python -m pytest -q` from the project root
(`python -m` adds the current directory to `sys.path`, so `import dashboard` works without installing).
Useful flags: `-x` stop at first failure, `-k name` select tests, `--tb=short` shorter tracebacks, `-q` quiet.
Exit code 0 means all tests passed; 1 means some failed; 5 means no tests were collected.

## Fixtures
```python
import pytest
from dashboard.app import create_app

@pytest.fixture
def app():
    return create_app({"TESTING": True, "MQTT_ENABLED": False})

@pytest.fixture
def client(app):
    return app.test_client()

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}
```
Fixtures are injected by argument name. Put shared fixtures in `tests/conftest.py`.

## Parametrize
```python
@pytest.mark.parametrize("raw,expected", [(b"512", {"value": 512}), (b'{"t": 1}', {"t": 1}), (b"oops", {"raw": "oops"})])
def test_parse(raw, expected):
    assert parse_payload(raw) == expected
```

## Mocking external systems
Never touch the real MQTT broker in unit tests. Use `monkeypatch.setattr(module, "mqtt", fake)` or `unittest.mock.MagicMock`
to replace the client; test message handlers as plain functions. `tmp_path` gives a temporary directory, `capsys` captures stdout.

## Exceptions and approximate values
`with pytest.raises(ValueError): parse("x")`. Compare floats with `assert x == pytest.approx(23.5)`.

## CI usage
In Jenkins/Docker run `python -m pytest -q --junitxml=reports/junit.xml` so the CI server can display results.
A failing test makes the build fail (non-zero exit), which blocks deployment.
