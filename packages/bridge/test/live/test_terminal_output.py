"""
Capturing what the process prints to its terminal, placing each line on its frame and
keeping the lines with the recording.
"""

from __future__ import annotations

import os

from cramera_bridge.documents import DocumentFile
from cramera_bridge.live.terminal_output import FramePlacement, TerminalCapture
from cramera_protocol.bundle.files import BundleFile
from cramera_protocol.bundle.index import ReservedSceneName
from cramera_protocol.bundle.scene import SceneDescription
from cramera_protocol.bundle.terminal_output import TerminalOutput, TerminalStream
from cramera_protocol.live import Capability

from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix

# %% capturing


def lines_printed_to(capture: TerminalCapture, stream: TerminalStream) -> list[str]:
    """
    :return: The lines the capture noted on one stream; the streams are read apart, so
        only the order within a stream is kept.
    """
    return [line.text for line in capture.lines if line.stream is stream]


def test_what_the_process_writes_is_captured_line_by_line():
    capture = TerminalCapture().start()
    os.write(1, b"Robot: Please follow me\n")
    os.write(2, b"[WARN] no person seen\nhalf a line")
    capture.stop()
    assert lines_printed_to(capture, TerminalStream.STANDARD_OUTPUT) == [
        "Robot: Please follow me"
    ]
    assert lines_printed_to(capture, TerminalStream.STANDARD_ERROR) == [
        "[WARN] no person seen",
        "half a line",
    ]


def test_the_output_still_reaches_the_terminal(capfd):
    capture = TerminalCapture().start()
    os.write(1, b"still shown\n")
    capture.stop()
    assert capfd.readouterr().out == "still shown\n"


def test_stopping_gives_the_streams_back():
    capture = TerminalCapture().start()
    capture.stop()
    os.write(1, b"after the capture\n")
    assert capture.lines == []


# %% frames


def test_a_line_is_placed_on_the_last_frame_recorded_before_it():
    placement = FramePlacement([10.0, 11.0, 12.0])
    assert placement.frame_of(9.0) == 0
    assert placement.frame_of(11.0) == 1
    assert placement.frame_of(11.5) == 1
    assert placement.frame_of(20.0) == 2
    assert FramePlacement([]).frame_of(11.0) is None


def test_the_live_output_holds_the_newest_lines_and_counts_all():
    times = iter([1.0, 2.0, 3.0])
    capture = TerminalCapture(descriptors={}, clock=lambda: next(times))
    for text in ("one", "two", "three"):
        capture.note_line(text, TerminalStream.STANDARD_OUTPUT)
    output = capture.output([0.0, 2.5], newest=2)
    assert [(line.text, line.frame) for line in output.lines] == [
        ("two", 0),
        ("three", 1),
    ]
    assert output.line_count == 3


# %% recording


def move_milk(kitchen, publisher) -> None:
    """
    Move the milk three times and record a frame after each move.
    """
    for step in range(3):
        kitchen.milk_connection.origin = HomogeneousTransformationMatrix.from_xyz_rpy(
            1.0 + 0.1 * step, 0.1, 0.9, reference_frame=kitchen.root
        )
        publisher.observe_state_change()


def test_a_captured_terminal_is_offered_live(publisher):
    assert Capability.TERMINAL_OUTPUT not in publisher.capabilities()
    publisher.terminal = TerminalCapture(descriptors={})
    assert Capability.TERMINAL_OUTPUT in publisher.capabilities()


def test_the_lines_a_run_printed_are_saved_with_it(publisher, kitchen, locations):
    publisher.terminal = TerminalCapture(descriptors={})
    publisher.terminal.note_line("before the run", TerminalStream.STANDARD_OUTPUT)
    move_milk(kitchen, publisher)
    publisher.terminal.note_line("after the run", TerminalStream.STANDARD_ERROR)
    publisher.finish_recording()
    bundle = locations.local_scenes / ReservedSceneName.RECORDING
    scene = DocumentFile(bundle / BundleFile.SCENE).read(SceneDescription)
    saved = DocumentFile(bundle / BundleFile.TERMINAL_OUTPUT).read(TerminalOutput)
    assert scene.terminal_output == BundleFile.TERMINAL_OUTPUT
    assert [(line.text, line.frame) for line in saved.lines] == [
        ("before the run", 0),
        ("after the run", len(publisher.recording.frames) - 1),
    ]


def test_a_run_whose_terminal_was_not_captured_saves_no_output(
    publisher, kitchen, locations
):
    move_milk(kitchen, publisher)
    publisher.finish_recording()
    bundle = locations.local_scenes / ReservedSceneName.RECORDING
    scene = DocumentFile(bundle / BundleFile.SCENE).read(SceneDescription)
    assert scene.terminal_output is None
    assert not (bundle / BundleFile.TERMINAL_OUTPUT).exists()
