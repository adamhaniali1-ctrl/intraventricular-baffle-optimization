"""Exercise both neural network interfaces with synthetic inputs, without fitting."""
import torch
from example import build
from research.finalrim.network import VSD
from research.generator.base.surface import sample
from research.selector.s4.geometry import x, y, encode, batch
from research.selector.s4.model import BaffleGraph


@torch.no_grad()
def main():
    torch.manual_seed(983)
    torch.set_num_threads(2)
    rim = VSD().eval()
    graph = BaffleGraph().eval()
    volume = torch.randn(1, 1, 64, 64, 64)
    output = rim(volume, torch.eye(4))
    assert output["loop"].shape == (3, 64, 3)
    assert all(torch.isfinite(t).all() for t in output.values())

    vertices, patches = build()
    wall = sample(vertices[:, 2], x, y)
    inlet = (abs(x - 3) < 1.5) & (abs(y - 7) < 1.5)
    inputs = batch([encode(wall, sample(z, x, y), inlet) for _, _, z in patches])
    assert inputs[0].shape == (2, 2, 28, 18)
    assert inputs[2].shape == (2, 28, 28)
    try:
        graph(*inputs)
    except RuntimeError as err:
        assert "No fitted baseline" in str(err)
    else:
        raise AssertionError("Uncalibrated inference must be rejected")
    out = graph(*inputs, debug=True)
    assert out.shape == (2, 2) and torch.isfinite(out).all()
    print("Random weights. Shape and numerical checks only.")
    for name, model, tensor in (("VSD-RimNet", rim, output["loop"]), ("BaffleGraph", graph, out)):
        count = sum(p.numel() for p in model.parameters() if p.requires_grad)
        print(f"{name}: {count:,} trainable parameters, output {list(tensor.shape)}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to retain assertions.")
    main()
