"""
A recording keeps every object it saw, also those that left the world before it ended,
such as the pieces a knife cut and cut again.
"""

from __future__ import annotations

from cramera_bridge.live.bundles import LiveBundleWriter
from cramera_bridge.live.recorded_objects import RecordedObjects
from cramera_bridge.live.recording import RecordedFrame
from cramera_bridge.live.world_model import ObjectKey, WorldModelView

FIRST_POSE = [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 1.0]
"""
Where an object is when the recording first poses it.
"""

LATER_POSE = [0.4, 0.5, 0.6, 0.0, 0.0, 0.0, 1.0]
"""
Where an object is later on.
"""


def frame(objects: dict) -> RecordedFrame:
    """
    :param objects: The pose of every object there is, by its key.
    :return: A frame posing only those objects.
    """
    return RecordedFrame(
        time=0.0, frames={}, base=None, objects=objects, model_bases={}
    )


def test_an_object_gone_before_the_end_is_kept_where_it_was_first_recorded(
    kitchen, tmp_path
):
    recorded = RecordedObjects()
    recorded.observe(WorldModelView.of_world(kitchen.world))
    milk = ObjectKey.of(kitchen.milk)
    with kitchen.world.modify_world():
        kitchen.world.remove_branch_from_world(kitchen.milk)
    model = WorldModelView.of_world(kitchen.world)
    recorded.observe(model)
    remaining = model.object_keys()
    frames = [
        frame({milk: FIRST_POSE, **{key: FIRST_POSE for key in remaining}}),
        frame({milk: LATER_POSE, **{key: LATER_POSE for key in remaining}}),
        frame({key: LATER_POSE for key in remaining}),
    ]
    objects = {
        description.key: description
        for description in LiveBundleWriter.objects(model, frames, tmp_path, recorded)
    }
    assert set(objects) == {milk, *remaining}
    assert objects[milk].spawn == FIRST_POSE
    assert objects[milk].box is not None or (tmp_path / objects[milk].mesh).is_file()


def test_an_object_that_appears_later_is_kept_with_the_others(kitchen, tmp_path):
    recorded = RecordedObjects()
    model = WorldModelView.of_world(kitchen.world)
    recorded.observe(model)
    keys = model.object_keys()
    late, *early = keys
    frames = [
        frame({key: FIRST_POSE for key in early}),
        frame({key: LATER_POSE for key in keys}),
    ]
    objects = LiveBundleWriter.objects(model, frames, tmp_path, recorded)
    spawns = {description.key: description.spawn for description in objects}
    assert spawns == {**{key: FIRST_POSE for key in early}, late: LATER_POSE}


def test_forgetting_drops_every_description(kitchen):
    recorded = RecordedObjects()
    recorded.observe(WorldModelView.of_world(kitchen.world))
    recorded.forget()
    assert recorded.descriptions == {}
    assert list(recorded.directory.iterdir()) == []
