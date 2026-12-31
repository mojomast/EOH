"""Hermes plugin entry point for God's Eye View."""
from pathlib import Path
from types import SimpleNamespace

from hermes_sdk import CommandContext, HookContext, Plugin, SetupContext, turn
from hermes_sdk.hooks import AddContext

from .gev import hermes_adapter as _sdk
from .gev import home, turn_state, watch
from .gev.hermes_tools import register_tools

plugin = Plugin()
_ROOT = Path(__file__).resolve().parent


class _State:
    def get(self, key, default=None):
        return _sdk.services().state.get(key, default)

    def set(self, key, value):
        return _sdk.services().state.set(key, value)


class _Llm:
    def complete(self, messages, **kwargs):
        return SimpleNamespace(text=_sdk.services().llm.complete(messages, **kwargs))


class _Declarations:
    state = _State()
    llm = _Llm()

    def register_tool(self, **kwargs):
        _sdk.add_tool(plugin, **kwargs)

    def register_system_prompt_section(self, name, content, max_chars=None):
        plugin.system_prompt_section(name, content, max_chars=max_chars)

    def register_hook(self, name, callback):
        if name != "pre_llm_call":
            raise ValueError(f"Unsupported hook: {name}")

        @plugin.on(turn.before_start)
        def godseye_turn(ctx: HookContext, event):
            with _sdk.bind(ctx.services):
                result = callback(**_sdk.event_payload(event))
            if isinstance(result, dict) and result.get("context"):
                return AddContext(result["context"])
            return None

    def register_command(self, name, callback, description="", args_hint=""):
        @plugin.command(name, description=description, args_hint=args_hint)
        def command(ctx: CommandContext, args: str) -> str:
            with _sdk.bind(ctx.services):
                return callback(args)

    def register_skill(self, name, path, description=""):
        plugin.skill(name, Path(path).relative_to(_ROOT), description=description)


# Declarations must not read or write profile data at import time.
def _defer_delivery(ctx):
    return {"hook": turn_state.ensure_hook(ctx), "inject": False}


from .gev import hermes_tools as _tools

_bind_watch_delivery = _tools.bind_watch_delivery
_tools.bind_watch_delivery = _defer_delivery
try:
    register_tools(_Declarations())
finally:
    _tools.bind_watch_delivery = _bind_watch_delivery


def _setup(ctx: SetupContext):
    with _sdk.bind(ctx.services):
        home.bind(_Declarations.state)
        try:
            watch.store().ensure_running()
        except Exception:
            pass


_sdk.activate(plugin, _setup)
