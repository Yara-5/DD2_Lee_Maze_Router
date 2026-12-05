# DD2_Lee_Maze_Router
Current Usage:

You can run the top file by

    python3 run.py route FILE [-o ROUTES]
    python3 run.py draw FILE ROUTES [-o SVG]
    
route : read the problem FILE, route all nets, print routes (or write to ROUTES).

draw : read the problem FILE and its routing output ROUTES, displays visualization (or save it to SVG).


Now supports routing multiple nets with rip up and route capability so that nets can be routed no matter their order.
