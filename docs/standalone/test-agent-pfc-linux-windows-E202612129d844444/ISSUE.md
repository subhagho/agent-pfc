<!-- insrc:artifact ISSUE-9d8444441bbfa220 -->

# Test agent-pfc on Linux and Windows

## What was asked

As asked: "create a separate issue for testing windows/linux, will do it on another machine".

This is test work, to be run on another machine. Use the branch `docs/pfc-context-and-benchmark` at commit cc469e8 or later.

Setup: install `uv`, then run `uv sync`. llama-cpp-python 0.3.38 is locked as a source package only, so it is built on the machine and needs a C/C++ compiler and CMake. `openssl` must be on the path, or the download tests that use a local HTTPS server are skipped. Behind a proxy that inspects TLS, set `SSL_CERT_FILE` to the proxy's certificate.

Run on each platform, and record the operating system, processor type, Python version and compiler:

1. `uv sync`, including whether llama-cpp-python builds.
2. `uv run pytest -rs`: record passed, failed and skipped, with each skip reason. The wheel build is checked by `tests/test_models_packaging.py`.
3. `uv run mypy .`
4. `uv run python tests/live/check_models.py HOME_FOLDER all`, which downloads and runs both default models and needs several GB.
5. Stop a model download part way, start it again, and check that it continues and passes verification.
6. Start two downloads of the same model at once, and check that the second waits for the first.

## Why

The code has only been run on macOS on Apple silicon. Requirement M7 (Agreed) asks for Linux, macOS and Windows, and the requirements document says Linux and Windows are untested.

Reading the code and type-checking from macOS shows these points to check. None of them has been run on Linux or Windows.

- `tests/live/check_models.py:11` imports `resource`, which Windows does not have, so the live check should fail to start there. A type check for Windows also reports it at `tests/live/check_models.py:58`.
- `tests/test_activity.py:416`, `tests/test_log_files.py:220`, `tests/test_log_files.py:223`, `tests/test_log_files.py:237` and `tests/test_log_files.py:542` create symbolic links with no skip. They should fail on a Windows account that may not create links.
- A type check for Windows also reports errors at `tests/test_log_files.py:558`, `tests/test_log_files.py:566` and `tests/test_log_files.py:567`, in tests of named pipes, which are skipped there when run.
- `src/agent_pfc/core/models/lock.py:71` takes the model file lock differently on Windows. Which errors there mean that another process holds the lock has only been tested with fakes.
- `src/agent_pfc/core/locations/layout.py:76` chooses folders differently on Windows, and `src/agent_pfc/core/activity/files.py:201` and `src/agent_pfc/core/activity/files.py:212` handle links and folder permissions differently.
- Several tests of permissions, named pipes and file symbolic links are skipped on Windows, so those behaviours are not covered there.

A type check run on macOS as if for Linux reports no issues.

## Change

Linux and Windows each have a recorded result for the steps above, naming the processor type tested. Every failure and unexpected skip is written down with its output. Fixing them is not part of this item: each fix is raised as its own item. The requirements document then states what was tested and what was not.

## Citations

- **[[c1]]** `stakeholder` `the user's request` — "create a separate issue for testing windows/linux, will do it on another machine"
- **[[c2]]** `doc` `docs/REQUIREMENTS.md:150` — "Support Linux, macOS and Windows."
- **[[c3]]** `doc` `docs/REQUIREMENTS.md:196` — "Linux and Windows are untested."
- **[[c4]]** `code` `tests/live/check_models.py:11` — "import resource"
- **[[c5]]** `code` `tests/test_activity.py:416` — "above.symlink_to(target, target_is_directory=True)"
- **[[c6]]** `code` `tests/test_log_files.py:220` — "above.symlink_to(target, target_is_directory=True)"
- **[[c7]]** `code` `src/agent_pfc/core/models/lock.py:71` — "if sys.platform == "win32":"
- **[[c8]]** `code` `src/agent_pfc/core/locations/layout.py:76` — "if sys.platform == "win32":"
- **[[c9]]** `code` `src/agent_pfc/core/activity/files.py:201` — "if folder.is_symlink() or folder.is_junction():"
- **[[c10]]** `code` `uv.lock` — "name = "llama-cpp-python""
- **[[c11]]** `step-output` `mypy --platform win32 on macOS: 5 errors in tests/test_log_files.py and tests/live/check_models.py`
