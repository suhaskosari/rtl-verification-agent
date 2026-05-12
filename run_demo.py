import asyncio
import sys

from agent.tools import inject_test_failures
from agent.graph import run_agent

# Ensure Unicode characters (arrows, em-dashes, etc.) print correctly on
# Windows terminals that default to cp1252.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    # 1. Seed sim_output/sim.log with synthetic failure lines
    print("Seeding demo log with test failures...")
    log_path = inject_test_failures()
    print(f"Demo log written to: {log_path}\n")

    # 2. Run the full LangGraph pipeline
    print("Starting LangGraph agent pipeline...")
    final_state = asyncio.run(run_agent())

    # 3. Print final state — one field per line
    print("\n" + "=" * 55)
    print("FINAL AGENT STATE")
    print("=" * 55)

    print(f"\n[current_step]\n  {final_state.get('current_step', '')}")

    rtl_preview = (final_state.get("rtl_code") or "")[:120].replace("\n", " ")
    print(f"\n[rtl_code]  (first 120 chars)\n  {rtl_preview}...")

    print(f"\n[uvm_sequences]\n{final_state.get('uvm_sequences', '(none)')}")

    failures = final_state.get("failures", [])
    print(f"\n[failures]  ({len(failures)} found)")
    for f in failures:
        print(f"  • {f}")

    print(f"\n[fix_suggestions]\n{final_state.get('fix_suggestions', '(none)')}")

    print("\n" + "=" * 55)
    print("=== AGENT RUN COMPLETE ===")
    print("=" * 55)


if __name__ == "__main__":
    main()
