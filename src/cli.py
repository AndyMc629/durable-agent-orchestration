"""Thin CLI for driving the demos.

    python -m src.cli run <demo> "<prompt>"
    python -m src.cli approve <workflow-id>
    python -m src.cli list
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from src.common.client import connect
from src.demos import DEMO_REGISTRY
from src.demos.approval.workflow import APPROVE_SIGNAL

logger = logging.getLogger(__name__)


async def _run(demo_name: str, prompt: str) -> None:
    demo = DEMO_REGISTRY.get(demo_name)
    if demo is None:
        logger.error("Unknown demo %r. Available: %s", demo_name, sorted(DEMO_REGISTRY))
        raise SystemExit(2)
    client = await connect()
    handle = await demo.start_workflow(client, prompt)
    logger.info("Started workflow id=%s (watch it at http://localhost:8233)", handle.id)
    result = await handle.result()
    # The one place user-facing output belongs on stdout.
    sys.stdout.write(f"\n=== {demo.name} result (workflow {handle.id}) ===\n{result}\n")


async def _approve(workflow_id: str) -> None:
    client = await connect()
    await client.get_workflow_handle(workflow_id).signal(APPROVE_SIGNAL)
    logger.info("Approval signal sent to %s", workflow_id)


def _list() -> None:
    for name, demo in sorted(DEMO_REGISTRY.items()):
        sys.stdout.write(f"{name:12s} {demo.description}\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="src.cli", description="Temporal x ADK demo runner")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="start a demo workflow and wait for its result")
    run_p.add_argument("demo", help=f"one of: {', '.join(sorted(DEMO_REGISTRY))}")
    run_p.add_argument("prompt", help="the user prompt for the agent")

    approve_p = sub.add_parser("approve", help="send the approval signal to a paused workflow")
    approve_p.add_argument("workflow_id")

    sub.add_parser("list", help="list available demos")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.command == "run":
        asyncio.run(_run(args.demo, args.prompt))
    elif args.command == "approve":
        asyncio.run(_approve(args.workflow_id))
    else:
        _list()


if __name__ == "__main__":
    main()
