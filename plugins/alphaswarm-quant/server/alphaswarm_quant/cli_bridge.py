"""Run the fixed workspace reads. Only the CLI handles sign-in.

A program the CLI starts in its own session may continue after the time limit.
"""

from contextlib import contextmanager, nullcontext
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

from .redact import redact
from .rpc import ToolError

CHECKED_AGAINST = "99be0c4b9bc8a3425f599533faecc8ba2b3a4161"
TIMEOUT = 30
PREVIEW_TIMEOUT = 60
MAX_OUTPUT = 2_000_000
NAME = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$"
RUN_ID = r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,120}$"

_COMMANDS = {
    "client_status": ("auth", "status"),
    "context_show": ("context", "show"),
    "client_examples": ("agents", "examples"),
    "client_agents": ("agents", "list"),
    "client_agent": ("agents", "describe"),
    "client_runs": ("agents", "runs"),
    "client_run": ("agents", "show-run"),
    "client_datasets": ("data", "datasets", "list"),
    "client_dataset": ("data", "datasets", "get"),
    "client_dataset_preview": ("data", "datasets", "preview"),
    "client_platform_status": ("status", "system"),
}
_ITEM_COMMANDS = {_COMMANDS[name] for name in (
    "client_agent", "client_run", "client_dataset", "client_dataset_preview"
)}
# A failed read can share the exit code for permission errors. Match answer
# diagnostics specifically so a warning about unreadable CLI settings is ignored.
_UNREADABLE = re.compile(
    rb"\b(?:unexpected identity|non-json|not (?:valid )?json|jsondecodeerror|"
    rb"(?:answer|response|payload|reply) (?:could not be (?:read|parsed|decoded)|"
    rb"(?:is|was) (?:invalid|malformed|unreadable))|"
    rb"(?:(?:invalid|malformed|unexpected|unreadable) |"
    rb"(?:could not|cannot|failed to|unable to) (?:read|parse|decode) (?:the )?)"
    rb"(?:identity |server |json )?(?:answer|response|payload|reply|json))\b",
    re.IGNORECASE,
)


def _setting(name):
    return os.environ.get("ALPHASWARM_" + name)


def _path_program():
    # Only search PATH. Older Windows versions of shutil.which also search the project.
    suffixes = [""]
    if os.name == "nt":
        suffixes = os.environ.get("PATHEXT", ".EXE;.CMD").split(";")
    for folder in os.get_exec_path():
        if not folder:
            continue
        for suffix in suffixes:
            candidate = Path(folder) / ("alphaswarm-cli" + suffix)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return str(candidate.absolute())
    return None


def _program():
    override = _setting("CLI")
    if override and not Path(override).is_absolute():
        raise ToolError("cli_not_installed", "Set ALPHASWARM_CLI to an absolute path.")
    path = override or _path_program()
    if not path or not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise ToolError("cli_not_installed", "The AlphaSwarm CLI was not found.")
    if os.name == "nt" and Path(path).suffix.lower() not in (".exe", ".cmd"):
        raise ToolError("cli_not_installed", "Use the AlphaSwarm CLI executable on Windows.")
    return path


def installation():
    """Resolve once for all status reads. Compare with shell lookup in this environment."""
    program = _program()
    shell = shutil.which("alphaswarm-cli")
    same = None
    if shell:
        same = os.path.normcase(os.path.realpath(shell)) == os.path.normcase(os.path.realpath(program))
    return program, "ALPHASWARM_CLI" if _setting("CLI") else "PATH", same


@contextmanager
def _windows_job(process):
    """Put the suspended CLI into a job before it can start any descendants."""
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    handle = ctypes.c_void_p(int(process._handle))
    try:
        if not job or not kernel.AssignProcessToJobObject(job, handle):
            raise OSError("Could not create a process job.")
        # Popen keeps only the process handle, not the primary thread handle.
        if ctypes.windll.ntdll.NtResumeProcess(handle) != 0:
            raise OSError("Could not resume the CLI.")
        yield
    except BaseException:
        if job:
            kernel.TerminateJobObject(job, 1)
        raise
    finally:
        if job:
            kernel.CloseHandle(job)


def _read_into(pipe, buffer):
    if os.name == "nt" and not isinstance(pipe, io.BytesIO):
        # Windows 3.9 cannot select on pipes or set them nonblocking.
        import _winapi
        import msvcrt

        try:
            available = _winapi.PeekNamedPipe(msvcrt.get_osfhandle(pipe.fileno()))[0]
        except OSError as exc:
            if exc.winerror == 109:  # ERROR_BROKEN_PIPE
                return 0
            raise
        if not available:
            return None
        buffer = buffer[:available]
    return pipe.readinto(buffer)


def _capture(process, timeout):
    """Read unbuffered pipes in one loop, sharing a deadline and one overflow byte."""
    deadline = time.monotonic() + timeout
    remaining = MAX_OUTPUT
    stdout, stderr = bytearray(), bytearray()
    pipes = {process.stdout: stdout, process.stderr: stderr}
    buffer = memoryview(bytearray(65536))
    try:
        if os.name != "nt":
            for pipe in pipes:
                if not isinstance(pipe, io.BytesIO):
                    os.set_blocking(pipe.fileno(), False)
        while pipes:
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired("alphaswarm-cli", timeout)
            idle = True
            for pipe in list(pipes):
                size = _read_into(pipe, buffer[:remaining + 1])
                if size is None:
                    continue
                idle = False
                if not size:
                    del pipes[pipe]
                elif size > remaining:
                    raise ToolError("answer_too_large", "The CLI output exceeded 2 MB.")
                else:
                    remaining -= size
                    pipes[pipe].extend(buffer[:size])
            if idle:
                time.sleep(min(.001 if os.name == "nt" else .005, max(0, deadline - time.monotonic())))
        process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        raise ToolError("timed_out", "The AlphaSwarm CLI took too long to respond.") from None
    except OSError:
        raise ToolError("cli_failed", "Could not read the CLI output.") from None
    finally:
        if process.poll() is None:
            process.kill()
    return stdout, stderr


def _failure(command, code, stdout, stderr):
    # The legacy CLI uses the same exit for several failures. Match its own
    # diagnostics, even after warnings, and never copy the response body.
    diagnostic = b" ".join(re.sub(rb"\x1b\[[0-9;]*m", b"", stderr).split())
    message = re.sub(rb"\x1b\[[0-9;]*m", b"", stdout)
    status = re.search(rb"\bx (\d{3}) (?:GET|POST)\b", diagnostic)
    if status:
        # The response body can contain arbitrary text, including sign-out messages.
        http = int(status[1])
        if http == 404 and command in _ITEM_COMMANDS:
            return ToolError("not_found", "The requested item was not found.")
        if http in (502, 503, 504):
            return ToolError("unreachable", "The CLI could not reach the service.")
        if http >= 500:
            code = 7
        elif http in (401, 403, 404):
            code = {401: 3, 403: 1, 404: 4}[http]
        else:
            return ToolError("cli_failed", f"The CLI request failed with HTTP status {http}.")
    elif (code == 3 or re.search(rb"(?m)^Not\s+logged\s+in\.[ \r]*$", message)
          or re.search(rb"\bx (?:Token is invalid or expired\.|No access token found\.|Not logged in\.)",
                       diagnostic)):
        code = 3
    elif re.search(rb"\bx No (?:backend|control plane|admin API) address is set", diagnostic):
        return ToolError("not_configured", "The CLI has no service address configured.")
    elif re.search(rb"\bx cannot reach ", diagnostic):
        return ToolError("unreachable", "The CLI could not reach the service.")
    elif _UNREADABLE.search(diagnostic):
        return ToolError("unreadable_answer", "The CLI received an unreadable answer.")
    unavailable = ("not_available_here", "This deployment does not offer that feature.")
    errors = {
        1: ("denied", "You do not have permission for this request."),
        2: ("cli_usage", f"The plugin sent an invalid command for {' '.join(command)}."),
        3: ("signed_out", "Sign in to the AlphaSwarm CLI in your own terminal."),
        4: unavailable,
        5: ("step_up_required", "The CLI requires additional verification in your terminal."),
        7: ("server_error", "The AlphaSwarm server could not complete the request."),
        8: unavailable,
    }
    return ToolError(*errors.get(code, ("cli_failed", f"The AlphaSwarm CLI exited with code {code}.")))


def _number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Invalid JSON number.")
    return value


def _execute(command, options, timeout, program=None):
    # On Windows CREATE_SUSPENDED lets us attach the job before the CLI runs.
    group = {"creationflags": 0x00000004} if os.name == "nt" else {"start_new_session": True}
    try:
        with subprocess.Popen([program or _program(), *command, *options], shell=False, bufsize=0,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, **group) as process:
            try:
                with _windows_job(process) if os.name == "nt" else nullcontext():
                    stdout, stderr = _capture(process, timeout)
            except BaseException:
                if os.name == "nt":
                    # Job setup itself may have failed while the CLI was suspended.
                    process.kill()
                elif hasattr(process, "pid"):
                    # Even an exited parent may have left a child holding the pipes.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except OSError:
                        # Gone already, or (macOS) only finished members are left.
                        # The refusal in flight, such as timed_out, must stay.
                        pass
                raise
    except FileNotFoundError:
        raise ToolError("cli_not_installed", "The AlphaSwarm CLI was not found.") from None
    except OSError:
        raise ToolError("cli_failed", "Could not start the AlphaSwarm CLI.") from None
    if process.returncode:
        raise _failure(command, process.returncode, stdout, stderr)
    try:
        text = stdout.decode("utf-8")
        if command == ("--version",):
            version, removed = redact(text.strip().removeprefix("alphaswarm-cli "))
            if not removed and not re.fullmatch(r"[0-9][A-Za-z0-9.!+_-]{0,99}", version):
                return None, 0
            return version, removed
        return redact(json.loads(text, parse_float=_number, parse_constant=_number))
    except (ValueError, RecursionError):
        if command == ("data", "datasets", "list"):
            raise ToolError("unreadable_answer",
                            "The CLI usually lists datasets as a table and did not return JSON.") from None
        raise ToolError("unreadable_answer", "The CLI returned an unreadable answer.") from None


def version(program):
    return _execute(("--version",), [], TIMEOUT, program)


def read(tool, arguments, program=None):
    command = _COMMANDS[tool]
    options = []
    if command in _ITEM_COMMANDS:
        field, pattern = ("run_id", RUN_ID) if tool == "client_run" else ("name", NAME)
        value = arguments.get(field)
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ToolError("invalid_arguments", f"Give a valid {field}.")
        options.append(value)
    if tool == "client_dataset_preview":
        rows = arguments.get("rows")
        if isinstance(rows, float) and rows.is_integer():
            rows = int(rows)
        if type(rows) is not int or not 1 <= rows <= 20:
            raise ToolError("invalid_arguments", "Request between 1 and 20 rows.")
        options.extend(["--rows", str(rows)])
    if command[0] != "data":
        options.extend(["--output", "json"])
    timeout = PREVIEW_TIMEOUT if tool == "client_dataset_preview" else TIMEOUT
    return _execute(command, options, timeout, program)
