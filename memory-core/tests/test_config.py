"""Step 1 validation: defaults load and env overrides work."""
import importlib


def _reload_config():
    import config
    return importlib.reload(config)


_ALL_KEYS = (
    "MEMORY_URL", "LOCAL_MODEL_URL", "SIM_GATE", "JUDGE_CONF_GATE",
    "RATE_LIMIT_SECS", "STAGE1_TYPES", "MAX_MATCHES",
    "ENABLE_NLI", "NLI_MODEL_NAME", "NLI_CONTRADICTION_GATE", "JUDGE_CONF_FLOOR",
)


def test_defaults(monkeypatch):
    for k in _ALL_KEYS:
        monkeypatch.delenv(k, raising=False)
    cfg = _reload_config()
    assert cfg.MEMORY_URL == "http://localhost:8090"
    # LOCAL_MODEL_URL collision resolved in favor of B's frozen default: unset =>
    # "" (judge fail-open). The standalone guard's old default (:8001/v1) was
    # dropped; set LOCAL_MODEL_URL via env for the GB10 demo. See handoff report.
    assert cfg.LOCAL_MODEL_URL == ""
    assert cfg.SIM_GATE == 0.80
    assert cfg.JUDGE_CONF_GATE == 0.70
    assert cfg.RATE_LIMIT_SECS == 60
    assert cfg.STAGE1_TYPES == ["tried_and_failed", "decision"]


def test_nli_defaults(monkeypatch):
    for k in _ALL_KEYS:
        monkeypatch.delenv(k, raising=False)
    cfg = _reload_config()
    # Default is False — validated negative result, see NLI_COMPARISON.md.
    assert cfg.ENABLE_NLI is False
    assert cfg.NLI_MODEL_NAME == "cross-encoder/nli-deberta-v3-small"
    assert cfg.NLI_CONTRADICTION_GATE == 0.70
    assert cfg.JUDGE_CONF_FLOOR == 0.50


def test_nli_env_overrides(monkeypatch):
    monkeypatch.setenv("ENABLE_NLI", "false")
    monkeypatch.setenv("NLI_MODEL_NAME", "some/other-model")
    monkeypatch.setenv("NLI_CONTRADICTION_GATE", "0.9")
    monkeypatch.setenv("JUDGE_CONF_FLOOR", "0.4")
    cfg = _reload_config()
    assert cfg.ENABLE_NLI is False
    assert cfg.NLI_MODEL_NAME == "some/other-model"
    assert cfg.NLI_CONTRADICTION_GATE == 0.9
    assert cfg.JUDGE_CONF_FLOOR == 0.4

    # ENABLE_NLI truthy parsing.
    monkeypatch.setenv("ENABLE_NLI", "1")
    assert _reload_config().ENABLE_NLI is True
    monkeypatch.setenv("ENABLE_NLI", "no")
    assert _reload_config().ENABLE_NLI is False

    for k in _ALL_KEYS:
        monkeypatch.delenv(k, raising=False)
    restored = _reload_config()
    assert restored.ENABLE_NLI is False  # shipped default


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("MEMORY_URL", "http://mem:9000")
    monkeypatch.setenv("LOCAL_MODEL_URL", "http://llm:9001/v1")
    monkeypatch.setenv("SIM_GATE", "0.5")
    monkeypatch.setenv("JUDGE_CONF_GATE", "0.9")
    monkeypatch.setenv("RATE_LIMIT_SECS", "10")
    monkeypatch.setenv("STAGE1_TYPES", "decision, note ,")
    cfg = _reload_config()
    assert cfg.MEMORY_URL == "http://mem:9000"
    assert cfg.LOCAL_MODEL_URL == "http://llm:9001/v1"
    assert cfg.SIM_GATE == 0.5
    assert cfg.JUDGE_CONF_GATE == 0.9
    assert cfg.RATE_LIMIT_SECS == 10
    assert cfg.STAGE1_TYPES == ["decision", "note"]

    # Restore module-level defaults for other tests: clear env THEN reload, so
    # the config module isn't left holding the overridden values.
    for k in ("MEMORY_URL", "LOCAL_MODEL_URL", "SIM_GATE", "JUDGE_CONF_GATE",
              "RATE_LIMIT_SECS", "STAGE1_TYPES", "MAX_MATCHES"):
        monkeypatch.delenv(k, raising=False)
    restored = _reload_config()
    assert restored.SIM_GATE == 0.80
