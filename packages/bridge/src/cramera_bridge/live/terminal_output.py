"""
Capturing what the process prints to its terminal while a run is published.

Standard output and standard error are captured where the operating system writes them,
so the prints of Python, its logging and what libraries written in C print are all
kept. Everything still reaches the terminal as before.
"""

from __future__ import annotations

import bisect
import os
import sys
import threading
import time
from dataclasses import dataclass, field

from typing_extensions import Callable, Dict, List, Optional, Sequence

from cramera_protocol.bundle.terminal_output import (
    TerminalLine,
    TerminalOutput,
    TerminalStream,
)

STANDARD_STREAMS: Dict[int, TerminalStream] = {
    1: TerminalStream.STANDARD_OUTPUT,
    2: TerminalStream.STANDARD_ERROR,
}
"""
The file descriptors of the process's standard streams, with the stream each is.
"""

READ_SIZE = 65536
"""
How many bytes one read from a captured stream takes at most.
"""

LINE_BREAK = b"\n"
"""
What ends a line.
"""

JOIN_TIMEOUT_SECONDS = 2.0
"""
How long stopping waits for a stream's reader, which a child process still holding the
stream keeps reading.
"""

LIVE_LINE_COUNT = 500
"""
How many of the newest lines a live viewer is sent.
"""

# %% one stream


@dataclass
class CapturedStream:
    """
    One file descriptor whose writes go through a pipe, from which every line is noted
    and passed on to where the descriptor wrote before.
    """

    descriptor: int
    """
    The file descriptor captured.
    """

    stream: TerminalStream
    """
    The stream it is.
    """

    note_line: Callable[[str, TerminalStream], None]
    """
    Called with every complete line read, without its line break.
    """

    original: int = field(init=False, default=-1)
    """
    A copy of the descriptor as it was before the capture, where the output goes on.
    """

    pipe_end: int = field(init=False, default=-1)
    """
    The end of the pipe the capture reads.
    """

    reader: Optional[threading.Thread] = field(init=False, default=None)
    """
    Reads the pipe until its writers closed it.
    """

    def start(self) -> None:
        """
        Let the descriptor write into a pipe that is read in a thread of its own.
        """
        self.original = os.dup(self.descriptor)
        self.pipe_end, writing_end = os.pipe()
        os.dup2(writing_end, self.descriptor)
        os.close(writing_end)
        self.reader = threading.Thread(
            target=self.read, name=f"terminal-{self.stream.value}", daemon=True
        )
        self.reader.start()

    def read(self) -> None:
        """
        Pass on every byte written and note every line, until the pipe is closed; a
        last line without a line break is noted then.
        """
        pending = b""
        while True:
            chunk = os.read(self.pipe_end, READ_SIZE)
            if not chunk:
                break
            self.pass_on(chunk)
            *lines, pending = (pending + chunk).split(LINE_BREAK)
            for line in lines:
                self.note_line(self.decoded(line), self.stream)
        if pending:
            self.note_line(self.decoded(pending), self.stream)

    def pass_on(self, chunk: bytes) -> None:
        """
        :param chunk: Bytes the process wrote, written on to where the descriptor wrote
            before the capture.
        """
        while chunk:
            chunk = chunk[os.write(self.original, chunk) :]

    @staticmethod
    def decoded(line: bytes) -> str:
        """
        :param line: A line as written, without its line break.
        :return: Its text, without the carriage return a progress bar ends with.
        """
        return line.decode(errors="replace").rstrip("\r")

    def stop(self) -> None:
        """
        Give the descriptor back what it wrote to before, which closes the pipe once no
        child process holds it, and wait for the reader to note the last line.
        """
        os.dup2(self.original, self.descriptor)
        self.reader.join(JOIN_TIMEOUT_SECONDS)
        os.close(self.original)
        if not self.reader.is_alive():
            os.close(self.pipe_end)


# %% the capture


@dataclass
class TerminalCapture:
    """
    Captures the lines the process prints to its standard streams, with when each was
    printed.
    """

    descriptors: Dict[int, TerminalStream] = field(
        default_factory=lambda: dict(STANDARD_STREAMS)
    )
    """
    The file descriptors captured, with the stream each is.
    """

    clock: Callable[[], float] = time.time
    """
    The wall clock lines are stamped with, the one recorded frames are stamped with.
    """

    lines: List[TerminalLine] = field(default_factory=list, init=False)
    """
    The lines printed, oldest first.
    """

    streams: List[CapturedStream] = field(default_factory=list, init=False)
    """
    The descriptors being captured.
    """

    lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    """
    Guards :attr:`lines`, which the readers add to while publishing threads read it.
    """

    def start(self) -> TerminalCapture:
        """
        Start capturing, after writing out what Python still buffers, so it is not
        taken for output of the run.

        :return: This capture.
        """
        self.flush_python_streams()
        for descriptor, stream in self.descriptors.items():
            captured = CapturedStream(
                descriptor=descriptor, stream=stream, note_line=self.note_line
            )
            captured.start()
            self.streams.append(captured)
        return self

    def stop(self) -> None:
        """
        Stop capturing; the lines stay. Stopping a stopped capture changes nothing.
        """
        self.flush_python_streams()
        for captured in self.streams:
            captured.stop()
        self.streams = []

    @staticmethod
    def flush_python_streams() -> None:
        """
        Write out what Python's standard streams buffer.
        """
        for stream in (sys.stdout, sys.stderr):
            if stream is not None:
                stream.flush()

    def note_line(self, text: str, stream: TerminalStream) -> None:
        """
        :param text: A line printed, without its line break.
        :param stream: The stream it was printed to.
        """
        line = TerminalLine(text=text, stream=stream, time=self.clock())
        with self.lock:
            self.lines.append(line)

    def output(
        self, frame_times: Sequence[float], newest: Optional[int] = None
    ) -> TerminalOutput:
        """
        :param frame_times: The wall-clock time of every recorded frame, in recording
            order.
        :param newest: How many of the newest lines to give, or None for all.
        :return: The lines, each on the last frame recorded before it was printed.
        """
        with self.lock:
            lines = list(self.lines)
        kept = lines if newest is None else lines[-newest:]
        return TerminalOutput(
            lines=[
                TerminalLine(
                    text=line.text,
                    stream=line.stream,
                    time=line.time,
                    frame=FramePlacement(frame_times).frame_of(line.time),
                )
                for line in kept
            ],
            line_count=len(lines),
        )


# %% placing lines on frames


@dataclass(frozen=True)
class FramePlacement:
    """
    Places moments on the frames of a recording.
    """

    frame_times: Sequence[float]
    """
    The wall-clock time of every frame, in recording order.
    """

    def frame_of(self, moment: float) -> Optional[int]:
        """
        :param moment: A wall-clock time.
        :return: The last frame recorded at or before it, the first frame for a moment
            before the recording began; None while no frame was recorded.
        """
        if not self.frame_times:
            return None
        return max(0, bisect.bisect_right(self.frame_times, moment) - 1)
