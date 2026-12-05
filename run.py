"""
Usage:
    python3 run.py route FILE [-o ROUTES]
    python3 run.py draw  FILE ROUTES [-o IMAGE]

route : read the problem FILE, route all nets, print routes (or write to ROUTES).
draw  : read the problem FILE and a ROUTES file produced by `route`, and draw it.
"""
import argparse
import sys
from dataclasses import dataclass, field

from classes import Block, Net, Problem, RoutingResult
from route import route_problem, check_solution
from draw import draw_routing_svg

def parse_problem(path: str) -> Problem:
    p = Problem()
    with open(path, "r", encoding="utf-8") as f:
        for lineno, raw in enumerate(f, start=1):
            line = raw.split("#", 1)[0].strip()  # drop comments/trailing spaces/newlines
            if not line:
                continue
            tok = line.split()
            directive, args = tok[0].lower(), tok[1:]
            try:
                if directive == ".grid":
                    p.width, p.height = int(args[0]), int(args[1])
                elif directive == ".via_cost":
                    p.via_cost = int(args[0])
                elif directive == ".block":
                    if len(args) != 5:
                        raise ValueError("expected 5 values")
                    layer = None if args[0] == "*" else int(args[0]) - 1
                    x1, y1, x2, y2 = map(int, args[1:])
                    p.blocks.append(Block(layer, min(x1, x2), min(y1, y2),
                                          max(x1, x2), max(y1, y2)))
                elif directive == ".net":
                    coords = list(map(int, args[1:]))
                    if len(coords) % 2:
                        raise ValueError("odd number of pin coordinates")
                    pins = [(coords[i], coords[i + 1]) for i in range(0, len(coords), 2)]
                    p.nets.append(Net(args[0], pins))
                else:
                    print(f"Line {lineno}: unknown directive '{directive}', skipped",
                          file=sys.stderr)
            except (IndexError, ValueError) as e:
                raise ValueError(f"{path}:{lineno}: bad '{directive}' line ({e}): "
                                 f"{raw.rstrip()!r}") from None
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run.py", description="Lee maze router")
    sub = ap.add_subparsers(dest="command", required=True)

    r = sub.add_parser("route", help="route the nets in FILE")
    r.add_argument("file", metavar="FILE", help="input file (grid, obstacles, nets)")
    r.add_argument("-o", "--output", help="write routes here instead of stdout")

    d = sub.add_parser("draw", help="draw FILE with the routes in ROUTES")
    d.add_argument("file", metavar="FILE", help="input file (grid, obstacles, nets)")
    d.add_argument("routes", metavar="ROUTES", help="routes file produced by 'route'")
    d.add_argument("-o", "--output", help="save image to this path instead of showing it")

    args = ap.parse_args(argv)
    try:
        problem = parse_problem(args.file)
        if args.command == "route":
            result = route_problem(problem)
            if args.output:
                with open(args.output, "w", encoding="utf-8") as f:
                    result.write(f)
            else:
                result.write(sys.stdout)
            #print(f"Routed {len(result.nets)}/{len(problem.nets)} nets", file=sys.stderr)
            #print(check_solution(problem, result))
        else:
            routing = RoutingResult.read(args.routes)
            svg = draw_routing_svg(problem, routing)

            if args.output:
                with open(args.output, "w", encoding="utf-8") as f:
                    f.write(svg)
            elif sys.stdout.isatty():
                import os
                import tempfile
                import webbrowser
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".svg", encoding="utf-8", delete=False) as f:
                    f.write(svg)
                    temp_path = f.name
                webbrowser.open("file://" + os.path.abspath(temp_path))
            else:
                print(svg)
    except (OSError, ValueError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()