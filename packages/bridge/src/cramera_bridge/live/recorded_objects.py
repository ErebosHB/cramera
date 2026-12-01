"""
The free objects a recording saw, each described when it first appeared, so that a
recording keeps the objects that left the world before it ended, such as the pieces a
knife cut a fruit into and cut again.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from typing_extensions import Dict, List

from cramera_bridge.export.world_models import ObjectFiles
from cramera_bridge.geometry import NumericPose
from cramera_bridge.live.world_model import ObjectKey, WorldModelView
from cramera_protocol.bundle.scene import ObjectDescription

# %% recorded objects


@dataclass
class RecordedObjects:
    """
    Describes each free object once, when a model first holds it, into a directory of
    its own laid out as a bundle, from which a recording's bundle takes the files of the
    objects its frames pose.
    """

    directory: Path = field(
        default_factory=lambda: Path(tempfile.mkdtemp(prefix="cramera-objects-"))
    )
    """
    Where the descriptions' files are written, as they lie in a bundle.
    """

    descriptions: Dict[str, ObjectDescription] = field(default_factory=dict)
    """
    The description of every object seen, by its key.
    """

    def observe(self, model: WorldModelView) -> None:
        """
        Describe each object of a model that no earlier model held, where it is now.

        :param model: The world's current model.
        """
        files = ObjectFiles(self.directory)
        for body in model.objects:
            key = ObjectKey.of(body)
            if key not in self.descriptions:
                self.descriptions[key] = files.describe(
                    body, key, NumericPose.of_entity(model.world, body).published()
                )

    def forget(self) -> None:
        """
        Drop every description and its files, for a recording starting afresh.
        """
        shutil.rmtree(self.directory, ignore_errors=True)
        self.directory.mkdir(parents=True)
        self.descriptions.clear()

    def written_into(
        self, bundle: Path, keys: List[str]
    ) -> Dict[str, ObjectDescription]:
        """
        Copy the files of every object seen into a bundle.

        :param bundle: The bundle being written.
        :param keys: The objects wanted, in their order.
        :return: The description of each wanted object seen, by its key.
        """
        shutil.copytree(self.directory, bundle, dirs_exist_ok=True)
        return {key: self.descriptions[key] for key in keys if key in self.descriptions}
