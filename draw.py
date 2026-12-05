from xml.etree.ElementTree import Element, SubElement, ElementTree, tostring
from collections import defaultdict

from classes import Problem, RoutingResult, Net, Block, RoutedNet, LAYER_BASE

def draw_routing_svg(problem: Problem, routing: RoutingResult,):
    """
    Coordinates are assumed to use the same grid coordinate
    system as the routing algorithm.
    """

    # Configuration
    CELL = 24
    MARGIN = 55
    HEADER = 65
    GAP = 55
    #LEGEND_WIDTH = 120

    palette = [
        "#e41a1c", "#377eb8", "#4daf4a",
        "#984ea3", "#ff7f00", "#a65628",
        "#f781bf", "#17becf", "#bcbd22",
        "#393b79", "#637939", "#8c6d31",
    ]

    net_colors = {
        net.name: palette[i % len(palette)]
        for i, net in enumerate(routing.nets)
    }

    # Determine layers
    layer_set = {
        cell[2]
        for net in routing.nets
        for branch in net.branches
        for cell in branch
    }
    layer_set.add(0)

    # Include layers containing layer-specific blocks
    layer_set.update(
        block.layer for block in problem.blocks
        if block.layer is not None
    )

    layers = sorted(layer_set)
    if not layers:
        raise ValueError("Routing contains no cells.")

    xmin, ymin = 0, 0
    xmax, ymax = problem.width - 1, problem.height - 1

    if problem.width <= 0 or problem.height <= 0:
        raise ValueError("Problem dimensions must be positive.")

    grid_width = problem.width * CELL
    grid_height = problem.height * CELL

    panel_width = grid_width + 2 * MARGIN
    panel_height = grid_height + HEADER + 2 * MARGIN

    svg_width = len(layers) * panel_width + (len(layers) - 1) * GAP
    legend_x = MARGIN
    legend_y = panel_height + 30

    svg_height = legend_y + 180 + len(routing.nets) * 32

    # SVG root
    root = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": str(svg_width),
            "height": str(svg_height),
            "viewBox": f"0 0 {svg_width} {svg_height}",
        }
    )
    SubElement(
        root, "rect",
        {
            "width": str(svg_width),
            "height": str(svg_height),
            "fill": "white",
        }
    )

    # Drawing helpers
    def text(parent, x, y, value, size=11, color="#222222", anchor="middle", weight="normal"):

        el = SubElement(
            parent, "text",
            {
                "x": str(x),
                "y": str(y),
                "font-family": "Arial, sans-serif",
                "font-size": str(size),
                "font-weight": weight,
                "fill": color,
                "text-anchor": anchor,
            }
        )

        el.text = str(value)
        return el

    def line(parent, x1, y1, x2, y2,
             color, width=3):

        SubElement(
            parent, "line",
            {
                "x1": str(x1),
                "y1": str(y1),
                "x2": str(x2),
                "y2": str(y2),
                "stroke": color,
                "stroke-width": str(width),
                "stroke-linecap": "round",
            }
        )

    def circle(parent, x, y, radius, color, stroke="#222222"):

        SubElement(
            parent, "circle",
            {
                "cx": str(x),
                "cy": str(y),
                "r": str(radius),
                "fill": color,
                "stroke": stroke,
                "stroke-width": "1.5",
            }
        )

    def pos(x, y, panel_x):
        return (panel_x + MARGIN + (x + 0.5) * CELL,
                MARGIN + HEADER + (problem.height - y - 0.5) * CELL)
    
    # Collect unique edges and vias per net
    net_edges = {}
    net_vias = {}

    for net in routing.nets:
        edges = set()
        vias = set()

        for branch in net.branches:
            for a, b in zip(branch, branch[1:]):
                if a == b:
                    continue

                edge = tuple(sorted((a, b)))
                if a[2] == b[2]:
                    edges.add(edge)
                else:
                    vias.add(edge)

        net_edges[net.name] = edges
        net_vias[net.name] = vias

    # Draw each layer
    for i, layer in enumerate(layers):

        panel_x = i * (panel_width + GAP)
        panel = SubElement(
            root, "g",
            {"id": f"layer-{layer}"}
        )

        # Panel title
        text(
            panel,
            panel_x + panel_width / 2,
            30,
            f"Metal Layer {layer + LAYER_BASE}",
            size=20,
            weight="bold",
        )

        # Panel border
        SubElement(
            panel, "rect",
            {
                "x": str(panel_x + 5),
                "y": "45",
                "width": str(panel_width - 10),
                "height": str(panel_height - 50),
                "fill": "none",
                "stroke": "#cccccc",
            }
        )

        # Grid
        gx = panel_x + MARGIN
        gy = MARGIN + HEADER
        grid_width = problem.width * CELL
        grid_height = problem.height * CELL

        # Vertical grid lines
        for j in range(problem.width + 1):
            x = gx + j * CELL
            line(panel, x, gy, x, gy + grid_height, "#dddddd", 1)

        # Horizontal grid lines
        for j in range(problem.height + 1):
            y = gy + j * CELL
            line(panel, gx, y, gx + grid_width, y, "#dddddd", 1)

        # X-axis labels
        for j in range(problem.width):
            if j % 5 == 0 or j == problem.width - 1:
                x = gx + (j + 0.5) * CELL
                text(panel, x, gy + grid_height + 25, j, size=9, color="#666666")

        # Y-axis labels
        for j in range(problem.height):
            if j % 5 == 0 or j == problem.height - 1:
                y = gy + (problem.height - 1 - j + 0.5) * CELL
                text(panel, gx - 25, y + 3, j, size=9, color="#666666")

        # Blocks
        for block in problem.blocks:
            if block.layer is not None and block.layer != layer:
                continue
            x = gx + block.x1 * CELL
            y = gy + (problem.height - 1 - block.y2) * CELL
            width = (block.x2 - block.x1 + 1) * CELL
            height = (block.y2 - block.y1 + 1) * CELL
            SubElement(
                panel, "rect",
                {
                    "x": str(x),
                    "y": str(y),
                    "width": str(width),
                    "height": str(height),
                    "fill": "#777777",
                    "fill-opacity": "0.25",
                    "stroke": "#333333",
                    "stroke-width": "1.5",
                }
            )
            text(
                panel,
                x + width / 2,
                y + height / 2,
                f"Block ({block.x1},{block.y1})",
                size=10,
                weight="bold",
            )

        # Wires
        for net in routing.nets:

            color = net_colors[net.name]

            for a, b in net_edges[net.name]:

                if a[2] != layer:
                    continue

                x1, y1 = pos(a[0], a[1], panel_x)
                x2, y2 = pos(b[0], b[1], panel_x)

                line(
                    panel,
                    x1, y1,
                    x2, y2,
                    color,
                    width=4,
                )

        # Vias
        for net in routing.nets:
            color = net_colors[net.name]

            for a, b in net_vias[net.name]:
                if layer not in (a[2], b[2]):
                    continue

                # Via is drawn at the same XY coordinate
                # on both connected layer panels.
                vx, vy = pos(a[0], a[1], panel_x)
                circle(
                    panel,
                    vx, vy,
                    6,
                    color,
                    stroke="#111111",
                )
                circle(
                    panel,
                    vx, vy,
                    2,
                    "white",
                    stroke="white",
                )

        # Pins
        for net in problem.nets:
            color = net_colors.get(net.name, "#333333")

            for pin_index, (x, y) in enumerate(net.pins):

                # Pins do not carry a layer in your Net class.
                # Draw each pin on the first layer for now.
                # This is an important assumption to verify.
                if layer != layers[0]:
                    continue

                px, py = pos(x, y, panel_x)
                SubElement(
                    panel, "polygon",
                    {
                        "points": (
                            f"{px},{py-7} "
                            f"{px+7},{py} "
                            f"{px},{py+7} "
                            f"{px-7},{py}"
                        ),
                        "fill": color,
                        "stroke": "#111111",
                        "stroke-width": "1",
                    }
                )
                text(
                    panel,
                    px + 9,
                    py - 9,
                    f"{net.name}_pin{pin_index}",
                    size=10,
                    color=color,
                    anchor="start",
                    weight="bold",
                )

    # Legend
    legend = SubElement(root, "g", {"id": "legend"})
    text(legend, legend_x, legend_y, "Routing Legend", size=20, weight="bold", anchor="start")

    header_y = legend_y + 35
    text(legend, legend_x, header_y, "Net", size=12, weight="bold", anchor="start")
    text(legend, legend_x + 115, header_y, "Pins", size=12, weight="bold")
    text(legend, legend_x + 170, header_y, "WL", size=12, weight="bold")
    text(legend, legend_x + 225, header_y, "Vias", size=12, weight="bold")

    original_nets = {net.name: net for net in problem.nets}

    for i, net in enumerate(routing.nets):
        y = header_y + 35 + i * 32
        color = net_colors[net.name]
        original_net = original_nets.get(net.name)
        pin_count = len(original_net.pins) if original_net else 0

        line(legend, legend_x, y - 4, legend_x + 18, y - 4, color, 5)
        text(legend, legend_x + 27, y, net.name, size=11, anchor="start")
        text(legend, legend_x + 115, y, pin_count)
        text(legend, legend_x + 170, y, net.wirelength)
        text(legend, legend_x + 225, y, net.vias)

    total_y = header_y + 55 + len(routing.nets) * 32

    line(legend, legend_x, total_y - 15, legend_x + 270, total_y - 15, "#888888", 1)
    text(legend, legend_x, total_y + 5, f"Total WL: {routing.wirelength}", size=12, weight="bold", anchor="start")
    text(legend, legend_x, total_y + 30, f"Total Vias: {routing.vias}", size=12, weight="bold", anchor="start")

    return tostring(root, encoding="unicode")