# -*- coding: utf-8 -*-
"""llmguard.py — architectural guard: replay must not call any LLM.

`run_eda.py` / `run_offline.py` never import a model SDK, never open a network connection and
never call `LlmGuard.call()`.  The counter below is the *single* source for
`perf.json.llmCallsDuringReplay`; the only way it could ever become non-zero is if some code
explicitly called `LlmGuard.call()` — which raises instead of contacting anything.

`tests/test_rc1.py::test_no_llm_runtime_dependency` additionally statically scans the canonical
package for LLM/network imports and asserts the counter is 0 after full mock replays.
"""


class LlmGuard:
    calls = 0

    @classmethod
    def call(cls, *args, **kwargs):  # pragma: no cover - must never be called during replay
        cls.calls += 1
        raise RuntimeError('LLM calls are forbidden during deterministic replay (architecture guard)')

    @classmethod
    def count(cls):
        return cls.calls
