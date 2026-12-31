import importlib.util
import sys
from pathlib import Path

from hermes_sdk.testing import FakeServices, TestHost


def test_sdk_activation_and_turn_context(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "godseye_sdk_test", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    assert not hasattr(module, "register")
    services = FakeServices(profile_home=tmp_path)
    with TestHost(module.plugin, services=services) as host:
        assert len(module.plugin.tools) == 11
        monitor = module.turn_state
        monkeypatch.setattr(monitor, "fetch_line", lambda session_id: "EOH map: ready")
        monkeypatch.setattr(monitor, "_alert_text", lambda session_id: "")
        monkeypatch.setattr(monitor, "_gl_text", lambda session_id: "")
        monkeypatch.setattr(monitor, "_motion_text", lambda session_id: "")
        result = host.fire_hook("pre_llm_call", {"session_id": "test", "user_message": "hello", "conversation_history": [], "is_first_turn": True})
        assert "EOH map: ready" in str(result)
        saved = module.home.set({"lat": 1, "lon": 2})
        assert module.home.get() == saved
