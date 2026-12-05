'''Classes used in run.py'''


from dataclasses import dataclass, field
from typing import TextIO

@dataclass
class Block:
    layer: int | None  # None = all layers
    x1: int
    y1: int
    x2: int
    y2: int


@dataclass
class Net:
    name: str
    pins: list[tuple[int, int]]


@dataclass
class Problem:
    width: int = 0
    height: int = 0
    via_cost: int = 1
    blocks: list[Block] = field(default_factory=list)
    nets: list[Net] = field(default_factory=list)


# Internally layers are 0-based; in the file they are printed with base 1
LAYER_BASE = 1

Cell = tuple[int, int, int]  # (x, y, layer)


@dataclass
class RoutedNet:
    name: str
    branches: list[list[Cell]] = field(default_factory=list)

    def _edges(self) -> set[frozenset[Cell]]:
        edges = set()
        for br in self.branches:
            for a, b in zip(br, br[1:]):
                if a != b:
                    edges.add(frozenset((a, b)))
        return edges

    @property
    def wirelength(self) -> int:
        n = 0
        for e in self._edges():
            a, b = tuple(e)
            if a[2] == b[2]:
                n += 1
        return n

    @property
    def vias(self) -> int:
        n = 0
        for e in self._edges():
            a, b = tuple(e)
            if a[2] != b[2]:
                n += 1
        return n


@dataclass
class RoutingResult:
    nets: list[RoutedNet] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)

    @property
    def wirelength(self) -> int:
        return sum(n.wirelength for n in self.nets)

    @property
    def vias(self) -> int:
        return sum(n.vias for n in self.nets)

    def write(self, out: TextIO) -> None:
        for net in self.nets:
            out.write(f"NET {net.name}\n")
            for br in net.branches:
                out.write("BRANCH\n")
                for x, y, l in br:
                    out.write(f"{x} {y} {l + LAYER_BASE}\n")
            out.write("END\n")
            out.write(f"WL {net.wirelength} VIAS {net.vias}\n")

    @classmethod
    def read(cls, path: str) -> "RoutingResult":
        result = cls()
        net = branch = None
        with open(path, "r", encoding="utf-8") as f:
            for lineno, raw in enumerate(f, start=1):
                tok = raw.split("#", 1)[0].split()  # trailing spaces
                if not tok:
                    continue
                try:
                    if tok[0] == "NET":
                        net = RoutedNet(tok[1])
                        result.nets.append(net)
                        branch = None
                    elif tok[0] == "BRANCH":
                        branch = []
                        net.branches.append(branch)
                    elif tok[0] == "END":
                        net = branch = None
                    elif tok[0] == "WL":
                        pass
                    else:
                        x, y, l = map(int, tok)
                        branch.append((x, y, l - LAYER_BASE))
                except (ValueError, AttributeError, IndexError):
                    raise ValueError(f"{path}:{lineno}: bad routes line: {raw.rstrip()!r}") from None
        return result