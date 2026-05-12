import pathlib
import subprocess

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_REPO_ROOT   = pathlib.Path(__file__).resolve().parent.parent
_RTL_FSM     = _REPO_ROOT / "rtl"        / "fsm.sv"
_TB_CPP      = _REPO_ROOT / "tb"         / "fsm_tb.cpp"
_SIM_OUTPUT  = _REPO_ROOT / "sim_output"
_SIM_LOG     = _SIM_OUTPUT / "sim.log"
_OBJ_DIR     = _REPO_ROOT / "obj_dir"
_SIM_BIN     = _OBJ_DIR   / "Vtraffic_light_fsm"

# Ensure sim_output/ always exists
_SIM_OUTPUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. run_verilator_simulation
# ---------------------------------------------------------------------------
def run_verilator_simulation() -> dict:
    """
    Build the Verilator model from rtl/fsm.sv + tb/fsm_tb.cpp, then execute
    the resulting binary and capture its output to sim_output/sim.log.

    Returns
    -------
    dict with keys:
        success  (bool)       – True if both build and run completed with rc=0
        log_path (str)        – Path to sim_output/sim.log
        error    (str | None) – Human-readable error message, or None on success
    """
    # --- Build step ---------------------------------------------------------
    build_cmd = [
        "verilator",
        "--cc", "--exe", "--build",
        "-Wall",
        str(_RTL_FSM),
        str(_TB_CPP),
        "--top-module", "traffic_light_fsm",
    ]

    try:
        build_result = subprocess.run(
            build_cmd,
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        msg = (
            "Verilator is not installed or not on PATH. "
            "Install it via 'apt install verilator' or from https://verilator.org."
        )
        _SIM_LOG.write_text(f"BUILD ERROR: {msg}\n", encoding="utf-8")
        return {"success": False, "log_path": str(_SIM_LOG), "error": msg}

    if build_result.returncode != 0:
        error_output = (build_result.stderr or build_result.stdout).strip()
        log_content  = f"BUILD FAILED (rc={build_result.returncode})\n{error_output}\n"
        _SIM_LOG.write_text(log_content, encoding="utf-8")
        return {
            "success":  False,
            "log_path": str(_SIM_LOG),
            "error":    f"Verilator build failed:\n{error_output}",
        }

    # --- Run step -----------------------------------------------------------
    try:
        run_result = subprocess.run(
            [str(_SIM_BIN)],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        msg = f"Simulation binary not found at {_SIM_BIN} — build may have placed it elsewhere."
        _SIM_LOG.write_text(f"RUN ERROR: {msg}\n", encoding="utf-8")
        return {"success": False, "log_path": str(_SIM_LOG), "error": msg}

    log_content = run_result.stdout
    if run_result.stderr:
        log_content += "\n--- STDERR ---\n" + run_result.stderr

    _SIM_LOG.write_text(log_content, encoding="utf-8")

    if run_result.returncode != 0:
        return {
            "success":  False,
            "log_path": str(_SIM_LOG),
            "error":    f"Simulation exited with rc={run_result.returncode}",
        }

    return {"success": True, "log_path": str(_SIM_LOG), "error": None}


# ---------------------------------------------------------------------------
# 2. inject_test_failures
# ---------------------------------------------------------------------------
def inject_test_failures() -> str:
    """
    Append synthetic failure lines to sim_output/sim.log so that
    parse_log_node and suggest_fixes_node can be exercised without a live
    Verilator installation.  Creates the file if it does not yet exist.

    Returns
    -------
    str – path to sim_output/sim.log
    """
    failure_lines = (
        "ERROR: state mismatch at cycle 5\n"
        "FAIL: output did not match expected RED=00\n"
    )

    if _SIM_LOG.exists():
        with _SIM_LOG.open("a", encoding="utf-8") as fh:
            fh.write(failure_lines)
    else:
        _SIM_LOG.write_text(failure_lines, encoding="utf-8")

    print(f"[inject_test_failures] Failures written to {_SIM_LOG}")
    return str(_SIM_LOG)
