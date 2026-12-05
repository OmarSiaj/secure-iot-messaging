"""Create an optional local config without replacing the supplied secure.conf."""
from pathlib import Path


def render(root):
    template = (Path(__file__).resolve().parent / "secure.conf").read_text()
    return template.replace("/home/omar/mqtt-lab", str(Path(root).resolve()))


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    target = root / "secure.local.conf"
    with target.open("x") as output:
        output.write(render(root))
    print(f"Created {target}")
