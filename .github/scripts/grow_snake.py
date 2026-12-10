"""Add up to eight tail segments to Platane's contribution SVG."""
from pathlib import Path
import re
import sys

MAX_LENGTH = 12


def remove_progress_bars(svg):
    """Remove the horizontal growth bars emitted by the contribution renderer."""
    return re.sub(r'<rect class="u u\d+"[^>]*/>', "", svg)


def grow_snake(svg):
    meals = sorted(
        float(time)
        for time in re.findall(r"@keyframes c\d+\{[\d.]+%\{[^{}]+\}([\d.]+)%,100%\{", svg)
    )
    if not meals:
        return remove_progress_bars(svg)

    head = re.search(r"@keyframes s0\{((?:[^{}]+\{[^{}]+\})+)\}", svg)
    body = re.findall(r'<rect class="s s\d+"[^>]*/>', svg)
    if head is None or len(body) != 4:
        raise ValueError("Unexpected contribution snake SVG format")

    path = {}
    for times, style in re.findall(r"([^{}]+)\{([^{}]+)\}", head[1]):
        for time in times.split(","):
            path[float(time.removesuffix("%"))] = style
    # The first movement is one grid square. Each tail segment follows a step later.
    step = min(time for time in path if time > 0)
    reset = max(path)
    duration = re.search(r"\.s\{[^}]*?(\d+ms)", svg)[1]
    css = []
    tail = []
    for length, meal in enumerate(meals[:MAX_LENGTH - len(body)], start=len(body)):
        name = f"growth{length}"
        lag = step * length
        frames = "".join(
            f"{time + lag:.3f}%{{{style}}}"
            for time, style in sorted(path.items())
            if time + lag < reset
        )
        css.extend([
            f"@keyframes {name}{{0%{{{path[0]}}}{frames}}}",
            f"@keyframes {name}Visible{{0%{{opacity:0}}"
            f"{meal}%{{opacity:1}}{reset}%,100%{{opacity:0}}}}",
            f".s.{name}{{opacity:0;animation:{name} {duration} linear infinite,"
            f"{name}Visible {duration} steps(1,end) infinite}}",
        ])
        tail.append(body[-1].replace('class="s s3"', f'class="s {name}"'))
    grown = (
        svg.replace("</style>", "".join(css) + "</style>", 1)
        .replace(body[0], "".join(reversed(tail)) + body[0], 1)
    )
    # Start a fresh round shortly after the final square disappears.
    cutoff = min(reset, meals[-1] + 7)
    if cutoff == reset:
        return remove_progress_bars(grown)

    def shorten(match):
        frames = {}
        for times, style in re.findall(r"([^{}]+)\{([^{}]+)\}", match[2]):
            for time in times.split(","):
                frames[float(time.removesuffix("%"))] = style
        before = {time: style for time, style in frames.items() if time <= cutoff}
        if not before:
            return match[0]
        last = max(before)
        following = min((time for time in frames if time > cutoff), default=None)
        final_style = before[last]
        if following is not None and final_style.startswith("transform:translate("):
            start = [float(n) for n in re.findall(r"(-?[\d.]+)px", final_style)]
            end = [float(n) for n in re.findall(r"(-?[\d.]+)px", frames[following])]
            progress = (cutoff - last) / (following - last)
            x, y = [a + (b - a) * progress for a, b in zip(start, end)]
            final_style = f"transform:translate({x:.3f}px,{y:.3f}px)"
        before[cutoff] = final_style
        rules = "".join(
            f"{time / cutoff * 100:.5f}%{{{style}}}"
            for time, style in sorted(before.items())
        )
        return f"@keyframes {match[1]}{{{rules}}}"

    grown = re.sub(r"@keyframes (\w+)\{((?:[^{}]+\{[^{}]+\})+)\}", shorten, grown)
    return remove_progress_bars(re.sub(
        r"(\d+)ms", lambda match: f"{round(int(match[1]) * cutoff / 100)}ms", grown
    ))


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        path = Path(filename)
        path.write_text(grow_snake(path.read_text(encoding="utf-8")), encoding="utf-8")
