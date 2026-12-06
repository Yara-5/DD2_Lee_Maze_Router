# AI use

## Core program (`run.py`): parsing and CL handling

**Tool:** Claude (Anthropic), model Claude Sonnet 5.5.
**Date(s):** 25/11/2026 to 26/11/2026

### What I asked

1. **Input parser.** I pasted an example input file and asked for Python code to read it, tolerating
   trailing spaces and line breaks. Claude wrote a parser for it: the `parse_problem` function.
2. **Command-line handling.** I asked for code in the main to accept `route FILE` and `draw FILE ROUTES` after I enountered errors with it.
   Claude wrote the `argparse` structure, including an output option and error messages.

### What I kept

- I kept the functions given above after validating their correctness.

### What I did not use AI for

- The Routing Algorithm which is in files `route.py`, `classes.py`.

## Visualization (`draw.py`)

**Tool:** ChatGPT
**Date:** 4/12/2026

### What I asked

1. **VSG Visualization** I provided the classes I mantain data in with a description of the desired visualization and had it provide me with a functions that draws it in VSG.

### What I kept

- I kept the function but it passed through many rounds of edits to reach the current visualization tool.

### What I did not use AI for

- Creating the data classes (they are the same one I used in the routing algorithms).


## Alternatives study (`experiments/`)

**Tool:** Claude (Anthropic), model Claude Sonnet 5.5.
**Date(s):** 3/12/2026 to 5/12/2026

### What I asked

1. **Explanations of three alternatives** 
2. **Support code for the experiments**, which the course AI policy allows:
   - `experiments/gen_cases.py`: random input generators and a writer for the `.txt` format
   - `experiments/bench.py`: runs methods on the same inputs, checks DR1-DR3, writes csv files
   - `experiments/plot.py`: figures from the csv files
   - `experiments/README.md`

3. **experiments/report** Some python scripts for extracting the required reports for the slides
4. **Debugging a result.** A* seemed to expand more cells than the full fill. Claude counted searches
   and rip-ups and showed the cause: A* picks different equal-cost branches, which changes how often nets
   are ripped up, so I now report cells expanded per search.

### What I kept

- I kept the files written above but editted them to be compatible with my own files.

### What I did not use AI for in this section

- The actual `experiments/variants.py` file that edits the steps of the routing algorithm.


## Slides & Presentation

**Tool:** Claude (Anthropic), model Claude Sonnet 5.5.
**Date:** 5/12/2026

### What I asked

1. **Slides Layout** I listed the slides content and asked it to generate a nice-looking layout for `slides.pptx` and `presentation.pptx`

### What I kept

- I kept the general layout with some fint size edits.

### What I did not use AI for

- Filling in the runs' results, pictures, and results commentary.