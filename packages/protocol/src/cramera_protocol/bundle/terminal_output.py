"""
What a run printed to its terminal: every line its process wrote to standard output or
standard error, with when it was written and the frame of the recording it belongs to.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from typing_extensions import List, Optional

from cramera_protocol.document import JsonDocument, document_field

# %% lines


class TerminalStream(StrEnum):
    """
    The stream a line was written to.
    """

    STANDARD_OUTPUT = "stdout"
    """
    Standard output, where a program prints what it reports.
    """

    STANDARD_ERROR = "stderr"
    """
    Standard error, where logging and warnings go.
    """


class TerminalLineKey(StrEnum):
    """
    The keys of a :class:`TerminalLine`.
    """

    TEXT = "text"
    """
    The line, without its line break.
    """

    STREAM = "stream"
    """
    The stream it was written to.
    """

    TIME = "time"
    """
    When it was written.
    """

    FRAME = "frame"
    """
    The frame of the recording it belongs to.
    """


@dataclass(kw_only=True)
class TerminalLine(JsonDocument):
    """
    One line the run printed.
    """

    text: str = document_field(TerminalLineKey.TEXT)
    """
    The line, without its line break; terminal colour codes are kept.
    """

    stream: TerminalStream = document_field(TerminalLineKey.STREAM)
    """
    The stream it was written to.
    """

    time: float = document_field(TerminalLineKey.TIME)
    """
    The wall-clock time it was written at, in seconds since the epoch.
    """

    frame: Optional[int] = document_field(TerminalLineKey.FRAME, default=None)
    """
    The last frame recorded before it was written, the first frame for a line written
    before the recording began; None while no frame was recorded.
    """


# %% output


class TerminalOutputKey(StrEnum):
    """
    The keys of a :class:`TerminalOutput`.
    """

    LINES = "lines"
    """
    The lines, oldest first.
    """

    LINE_COUNT = "lineCount"
    """
    How many lines were written in all.
    """


@dataclass(kw_only=True)
class TerminalOutput(JsonDocument):
    """
    The lines a run printed, oldest first: in a bundle all of them, in the answer to a
    live viewer the newest.
    """

    lines: List[TerminalLine] = document_field(
        TerminalOutputKey.LINES, default_factory=list
    )
    """
    The lines, oldest first.
    """

    line_count: int = document_field(TerminalOutputKey.LINE_COUNT, default=0)
    """
    How many lines the run wrote in all, also those :attr:`lines` leaves out.
    """
