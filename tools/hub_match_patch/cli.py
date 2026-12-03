"""Headless CLI for the Hub v2 match runner and Elo ranking.

Examples::

    python -m tools.hub_match match --engine A=target/release/frisian-draughts.exe \
        --engine B=target/release/frisian-draughts.exe --depth 2 --rounds 1 \
        --output tools/hub_match/runs/smoke

    python -m tools.hub_match match --config engines.json --rounds 2 \
        --positions openings.txt --seed 7 --output runs/round-robin

    python -m tools.hub_match rank runs/round-robin/games.json --anchor EngineA

``python -m tools.hub_match --help`` and ``match --help`` do not import Tk.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from tools.testbench import matches
from tools.testbench import start_positions as starts
from tools.testbench.referee import Referee

from . import __version__
from .book import load_book, parse_seed, require_samples
from .engines import (
    entrant_from_fields,
    find_default_engine,
    find_referee,
    parse_parameters,
    preflight_entrants,
)
from .runner import (
    format_summary,
    rank_from_games,
    run_match,
)


def _add_engine_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", type=Path,
                        help="version-1 engine JSON (name, executable, arguments, cwd, parameters)")
    parser.add_argument("--engine", action="append", default=[], metavar="NAME=EXE",
                        help="engine entry; repeat for N-engine play (default arguments: hub)")
    parser.add_argument("--arg", action="append", default=[], metavar="ARG",
                        help="launch argument for every --engine entry (default: hub)")
    parser.add_argument("--cwd", help="working directory for every --engine entry")
    parser.add_argument("--param", action="append", default=[], metavar="NAME=VALUE",
                        help="Hub set-param value for every engine; repeatable")
    parser.add_argument("--white", metavar="EXE", help="two-engine convenience: engine A executable")
    parser.add_argument("--black", metavar="EXE", help="two-engine convenience: engine B executable")
    parser.add_argument("--white-name", help="engine A display name")
    parser.add_argument("--black-name", help="engine B display name")
    parser.add_argument("--white-arg", action="append", default=[], metavar="ARG",
                        help="engine A launch argument (repeatable; default: hub)")
    parser.add_argument("--black-arg", action="append", default=[], metavar="ARG",
                        help="engine B launch argument (repeatable; default: hub)")
    parser.add_argument("--white-cwd", help="engine A working directory")
    parser.add_argument("--black-cwd", help="engine B working directory")


def _unique_names(entrants):
    used = set()
    result = []
    for entrant in entrants:
        base = entrant.name.strip() or "engine"
        name = base
        suffix = 2
        while name in used:
            name = f"{base} ({suffix})"
            suffix += 1
        used.add(name)
        if name != entrant.name:
            result.append(matches.Entrant(name, entrant.profile,
                                          entrant.parameters, entrant.revision,
                                          entrant.capabilities))
        else:
            result.append(entrant)
    return result


def _build_entrants(args) -> list[matches.Entrant]:
    supplied = [bool(args.config), bool(args.engine), bool(args.white or args.black)]
    if sum(supplied) > 1:
        raise ValueError("choose one of --config, --engine or --white/--black")
    global_parameters = parse_parameters("; ".join(args.param)) if args.param else {}
    global_arguments = tuple(args.arg) if args.arg else None

    if args.config:
        entrants = matches.load_config(args.config)
    elif args.white or args.black:
        if not (args.white and args.black):
            raise ValueError("--white and --black must be given together")
        a_arguments = tuple(args.white_arg) if args.white_arg else (global_arguments or ("hub",))
        b_arguments = tuple(args.black_arg) if args.black_arg else (global_arguments or ("hub",))
        entrants = [
            entrant_from_fields(args.white_name or Path(args.white).stem, args.white,
                                arguments=a_arguments, cwd=args.white_cwd,
                                parameters=global_parameters),
            entrant_from_fields(args.black_name or Path(args.black).stem, args.black,
                                arguments=b_arguments, cwd=args.black_cwd,
                                parameters=global_parameters),
        ]
    elif args.engine:
        entrants = []
        for spec in args.engine:
            if "=" in spec:
                name, executable = spec.split("=", 1)
            else:
                name, executable = Path(spec).stem, spec
            entrants.append(entrant_from_fields(
                name, executable,
                arguments=global_arguments or ("hub",), cwd=args.cwd,
                parameters=global_parameters))
    else:
        # Convenience self-play smoke: the same project engine under two names.
        entrants = []
        executable = find_default_engine()
        for name in ("Frisian A", "Frisian B"):
            entrants.append(entrant_from_fields(
                name, executable, arguments=global_arguments or ("hub",),
                cwd=args.cwd, parameters=global_parameters))
    entrants = _unique_names(entrants)
    preflight_entrants(entrants)
    return entrants


def _load_positions(args) -> list[dict]:
    positions = []
    if args.positions:
        path = Path(args.positions)
        if path.suffix.lower() == ".json":
            positions.extend(starts.load(path))
        else:
            positions.extend(starts.parse_text(path.read_text(encoding="utf-8-sig")))
    if getattr(args, "book", None):
        positions.extend(load_book(args.book))
    for number, fen in enumerate(args.fen or [], 1):
        positions.append(starts.position(f"CLI position {number}", fen))
    if not positions:
        positions.append(starts.position())
    return positions


def _configure_match_parser(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    _add_engine_arguments(parser)
    parser.add_argument("--referee", help="Rust rules referee executable "
                        "(default: auto-detect target/release or target/debug)")
    parser.add_argument("--positions", type=Path,
                        help="FEN text file (one per line) or version-1 start-position JSON")
    parser.add_argument("--book", type=Path,
                        help="opening book: FEN text file with many balanced starts (e.g. from "
                             "scan/tools/bookdump); use with --samples N to play N random ones")
    parser.add_argument("--fen", action="append", default=[], metavar="FEN",
                        help="start position FEN; repeatable")
    parser.add_argument("--samples", type=int, default=0,
                        help="randomly select this many enabled starts (0 = all)")
    parser.add_argument("--seed", type=parse_seed, default=0,
                        help="start-selection seed (default 0); 'random' picks a fresh one "
                             "and prints it")
    parser.add_argument("--rounds", type=int, default=1,
                        help="colour-swapped rounds per position per pairing (default 1)")
    parser.add_argument("--parallel", type=int, default=1, help="games in parallel (default 1)")
    parser.add_argument("--master", help="gauntlet: only pairings involving this engine")
    parser.add_argument("--anchor", help="Elo anchor engine (default: field mean zero)")
    parser.add_argument("--prior", type=float, default=1e-4,
                        help="ridge prior for the N-engine fit (default 1e-4)")
    control = parser.add_mutually_exclusive_group()
    control.add_argument("--depth", type=int, help="fixed search depth (default 4)")
    control.add_argument("--move-time", type=float, help="seconds per move")
    control.add_argument("--clock", type=float, help="initial clock per engine, seconds")
    parser.add_argument("--increment", type=float, default=0.0, help="clock increment, seconds")
    parser.add_argument("--max-plies", type=int, default=200)
    parser.add_argument("--response-timeout", type=float, default=60.0)
    parser.add_argument("--clock-margin", type=float, default=0.05)
    parser.add_argument("--output", type=Path, help="new report directory (JSON, PDN, CSV, summary)")
    parser.add_argument("--max-consecutive-invalid", type=int, default=8,
                        help="abort after this many consecutive invalid/error games "
                             "(default 8; 0 disables early abort)")
    parser.add_argument("--bootstrap-samples", type=int, default=1000,
                        help="paired-position bootstrap resamples for the cluster "
                             "CIs (default 1000; 0 disables)")
    parser.add_argument("--quiet", action="store_true", help="only print the final summary")
    parser.add_argument("--verbose", action="store_true", help="print search-info events")
    return parser


def _limits_from_args(args) -> matches.MatchLimits:
    if args.depth is None and args.move_time is None and args.clock is None:
        depth = 4
    else:
        depth = args.depth
    try:
        return matches.MatchLimits(
            depth=depth, move_time=args.move_time, clock=args.clock,
            increment=args.increment, max_plies=args.max_plies,
            response_timeout=args.response_timeout, clock_margin=args.clock_margin)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc


def _print_event(event, *, quiet: bool, verbose: bool) -> None:
    kind = event.get("type")
    if quiet:
        return
    if kind == "game-started":
        print(f"[{event.get('game')}/{event.get('total')}] "
              f"{event.get('white')} vs {event.get('black')} "
              f"({event.get('position_name', '')})", flush=True)
    elif kind == "game-finished":
        record = event["record"]
        print(f"    {record.get('result')}  ({record.get('termination')})"
              + (f"  error={record['errors'][-1]['message']}"
                 if record.get("errors") else ""), flush=True)
    elif kind == "search-info" and verbose:
        fields = event.get("fields", {})
        print(f"    info {event.get('engine')}: " + " ".join(
            f"{key}={value}" for key, value in fields.items()), flush=True)


def _command_match(args) -> int:
    entrants = _build_entrants(args)
    referee_path = find_referee(args.referee)
    referee = Referee(referee_path)
    positions = _load_positions(args)
    require_samples(positions, args.samples, from_book=bool(args.book))
    if args.book:
        print(f"book: {len(positions)} positions, sampling {args.samples or 'all'} with seed {args.seed}",
              flush=True)
    limits = _limits_from_args(args)
    result = run_match(
        entrants, referee, limits, positions=positions, rounds=args.rounds,
        parallel=args.parallel, master=args.master, anchor=args.anchor,
        seed=args.seed, samples=args.samples, output=args.output,
        on_event=lambda event: _print_event(event, quiet=args.quiet,
                                            verbose=args.verbose),
        prior=args.prior,
        max_consecutive_invalid=args.max_consecutive_invalid,
        bootstrap_samples=args.bootstrap_samples,
    )
    print()
    print(format_summary(result.summary))
    if result.output is not None:
        print()
        print(f"reports: {result.output}")
        print(f"JSON:    {result.output / 'games.json'} (+ summary.json)")
        print(f"PDN:     {result.output / 'games.pdn'}")
        print(f"CSV:     {result.output / 'standings.csv'}, "
              f"{result.output / 'positions.csv'}")
        print(f"compare: python -m tools.hub_match compare "
              f"\"{result.output}\" <other-run>")
    return 1 if result.summary["games_invalid"] or not result.summary["games_scored"] else 0


def _configure_rank_parser(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("games", type=Path, help="games.json produced by a match")
    parser.add_argument("--names", help="comma-separated engine order (default: first appearance)")
    parser.add_argument("--anchor", help="Elo anchor engine (default: field mean zero)")
    parser.add_argument("--prior", type=float, default=1e-4)
    parser.add_argument("--bootstrap-samples", type=int, default=1000,
                        help="paired-position bootstrap resamples (default 1000; 0 disables)")
    parser.add_argument("--json", type=Path, help="write the full summary JSON here")
    return parser


def _command_rank(args) -> int:
    from .runner import load_games
    seed = 0
    identity = {}
    manifest_path = args.games.parent / "manifest.json"
    if manifest_path.is_file():
        try:
            identity = json.loads(manifest_path.read_text(encoding="utf-8"))
            seed = int(identity.get("seed", 0))
        except (OSError, ValueError, TypeError):
            identity = {}
            seed = 0
    summary = rank_from_games(
        load_games(args.games), names=args.names,
        anchor=args.anchor, prior=args.prior, seed=seed,
        positions=identity.get("positions"),
        source_positions_sha256=identity.get("source_positions_sha256"),
        source_positions_set_sha256=identity.get("source_positions_set_sha256"),
        source_positions_count=identity.get("source_positions_count"),
        rounds=int(identity.get("rounds") or 1),
        samples=int(identity.get("samples") or 0),
        parallel=identity.get("parallel"),
        started_at=identity.get("started_at"),
        finished_at=identity.get("finished_at"),
        duration_seconds=identity.get("duration_seconds"),
        bootstrap_samples=args.bootstrap_samples,
        aborted=bool(identity.get("aborted")),
        abort_reason=identity.get("abort_reason"),
        first_invalid_error=identity.get("first_invalid_error"),
        games_scheduled=identity.get("games_scheduled"),
        games_cancelled=int(identity.get("games_cancelled") or 0),
        max_consecutive_invalid=int(
            identity.get("max_consecutive_invalid") or 8),
    )
    print(format_summary(summary))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"\nsummary JSON: {args.json}")
    return 0 if summary["games_scored"] else 1


def _configure_compare_parser(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("a", type=Path, help="run A: report directory or games.json")
    parser.add_argument("b", type=Path, help="run B: report directory or games.json")
    parser.add_argument("--engine", help="engine whose per-position score is compared "
                                        "(default: top-ranked engine common to both runs)")
    parser.add_argument("--json", type=Path, help="write the machine-readable comparison here")
    return parser


def _command_compare(args) -> int:
    from .compare import compare_runs, format_comparison, load_run
    view_a = load_run(args.a)
    view_b = load_run(args.b)
    result = compare_runs(view_a, view_b, engine=args.engine)
    print(format_comparison(result))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"\ncomparison JSON: {args.json}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tools.hub_match",
        description="Two-engine and N-engine Hub v2 match runner with Elo ranking")
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.add_parser("gui", help="launch the Tkinter GUI")
    match_parser = subparsers.add_parser(
        "match", help="run a headless match", description="Run a two-engine or N-engine Hub v2 match")
    _configure_match_parser(match_parser)
    rank_parser = subparsers.add_parser(
        "rank", help="rank an existing games.json",
        description="Recompute Elo standings from a games.json report")
    _configure_rank_parser(rank_parser)
    compare_parser = subparsers.add_parser(
        "compare", help="compare two run reports",
        description="Compare two hub_match runs: limits, W/D/L deltas, ratings "
                    "and the positions that differed")
    _configure_compare_parser(compare_parser)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    try:
        if args.command == "match":
            return _command_match(args)
        if args.command == "rank":
            return _command_rank(args)
        if args.command == "compare":
            return _command_compare(args)
        if args.command == "gui":
            from .gui import launch
            return launch()
        raise ValueError(f"unknown command {args.command!r}")
    except (ValueError, FileNotFoundError, FileExistsError, OSError) as exc:
        print(f"error: {exc}")
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
