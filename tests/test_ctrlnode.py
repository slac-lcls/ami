import numpy as np
from qtpy import QtCore

import ami.graph_nodes as gn
from ami.flowchart.library.Accumulators import PickN
from ami.flowchart.library.Display import ScalarPlot, ScatterPlot
from ami.flowchart.library.Numpy import Binning, Binning2D, Projection


def test_projection(qtbot):

    node = Projection("projection")
    widget = node.ctrlWidget()
    # showing windows steals focus after the tests exit, its not necessary for the test, and is annoying
    # widget.show()
    qtbot.addWidget(widget)

    assert node.values["axis"] == 0
    qtbot.keyPress(node.ctrls["axis"], QtCore.Qt.Key_Up)
    assert node.values["axis"] == 1

    inputs = {"In": node.name()}
    op = node.to_operation(inputs=inputs, outputs=["projection.Out"])
    mop = gn.Map(
        name="projection_operation",
        inputs=list(inputs.values()),
        outputs=[node.name() + ".Out"],
        func=lambda a: np.sum(a, axis=1),
    )

    assert op.name == mop.name
    assert op.inputs == mop.inputs
    assert op.outputs == mop.outputs


def test_pickn(qtbot):

    node = PickN("pickn")
    widget = node.ctrlWidget()
    # widget.show()
    qtbot.addWidget(widget)

    assert node.values["N"] == 2
    qtbot.keyPress(node.ctrls["N"], QtCore.Qt.Key_Up)
    assert node.values["N"] == 3

    inputs = {"In": node.name()}
    outputs = ["pickn.Out"]
    op = node.to_operation(inputs=inputs, outputs=outputs)
    pop = gn.PickN(name="pickn_operation", inputs=list(inputs.values()), outputs=[node.name() + ".Out"], N=3)

    assert op.name == pop.name
    assert op.inputs == pop.inputs
    assert op.outputs == pop.outputs
    assert op.N == pop.N


def test_binning(qtbot):

    node = Binning("binning")
    widget = node.ctrlWidget()
    # widget.show()
    qtbot.addWidget(widget)

    assert node.values["bins"] == 10
    qtbot.keyPress(node.ctrls["bins"], QtCore.Qt.Key_Up)
    qtbot.keyPress(node.ctrls["bins"], QtCore.Qt.Key_Up)
    assert node.values["bins"] == 12

    assert node.values["range min"] == 1
    qtbot.keyPress(node.ctrls["range min"], QtCore.Qt.Key_Down)
    assert node.values["range min"] == 0

    assert node.values["range max"] == 100
    for i in range(0, 10):
        qtbot.keyPress(node.ctrls["range max"], QtCore.Qt.Key_Up)
    assert node.values["range max"] == 110

    op = node.to_operation(inputs={"In": node.name()}, outputs=["binning.out"])
    assert len(op) == 3
    assert type(op[0]) is gn.Map
    assert type(op[1]) is gn.Accumulator


def test_binning2d(qtbot):

    node = Binning2D("binning2d")
    widget = node.ctrlWidget()
    # widget.show()
    qtbot.addWidget(widget)

    op = node.to_operation(inputs={"X": "X", "Y": "Y"}, outputs=["xbins", "ybins", "counts"])
    assert len(op) == 3
    assert type(op[0]) is gn.Map
    assert type(op[1]) is gn.Accumulator

    # scalar inputs of any numeric type (e.g. int sources) and arrays must all bin
    for x, y, total in [(np.int64(7), np.int64(5), 1), (7.5, 5.5, 1), (np.array([2.0, 3.0]), np.array([4.0, 5.0]), 2)]:
        xbins, ybins, counts = op[0].func(x, y)
        assert xbins.shape == (11,)
        assert ybins.shape == (11,)
        assert counts.shape == (10, 10)
        assert counts.sum() == total


def test_scatterplot(qtbot):

    node = ScatterPlot("scatter")
    widget = node.ctrlWidget()
    # widget.show()
    qtbot.addWidget(widget)

    assert node.values["Num Points"] == 100
    qtbot.keyPress(node.ctrls["Num Points"], QtCore.Qt.Key_Up)
    assert node.values["Num Points"] == 101

    inputs = {"X": "X", "Y": "Y"}
    op = node.to_operation(inputs=inputs, outputs=["x", "y"])
    assert type(op[0]) is gn.RollingBuffer
    assert type(op[1]) is gn.Map
    assert op[0].N == 101

    node.addInput(removable=True)
    assert len(node.terminals) == 4
    for t in ["X", "Y", "X.1", "Y.1"]:
        assert t in node.terminals
        assert node.terminals[t].isInput()

    assert not node.terminals["X"].isRemovable()
    assert not node.terminals["Y"].isRemovable()
    assert node.terminals["X.1"].isRemovable()
    assert node.terminals["Y.1"].isRemovable()


def test_scalarplot(qtbot):

    node = ScalarPlot("scalar")
    widget = node.ctrlWidget()
    # widget.show()
    qtbot.addWidget(widget)

    assert node.values["Num Points"] == 100
    qtbot.keyPress(node.ctrls["Num Points"], QtCore.Qt.Key_Down)
    qtbot.keyPress(node.ctrls["Num Points"], QtCore.Qt.Key_Down)
    assert node.values["Num Points"] == 98

    inputs = {"Y": "Y"}
    op = node.to_operation(inputs=inputs, outputs=["y"])[0]
    assert type(op) is gn.RollingBuffer
    assert op.N == 98

    node.addInput(removable=True)
    assert len(node.terminals) == 2
    assert "Y" in node.terminals
    assert node.terminals["Y"].isInput()
    assert "Y.1" in node.terminals
    assert node.terminals["Y.1"].isInput()

    assert not node.terminals["Y"].isRemovable()
    assert node.terminals["Y.1"].isRemovable()
