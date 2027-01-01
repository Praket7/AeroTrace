"""Capture and delivery identity for in-memory camera frame lineage."""
from dataclasses import dataclass
from uuid import uuid4

from aerotrace.gazebo_camera import CameraFrame


def _id(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{name} must be a nonempty string')


@dataclass(frozen=True)
class CapturedFrame:
    capture_id: str
    frame: CameraFrame

    def __post_init__(self):
        _id(self.capture_id, 'capture_id')
        if not isinstance(self.frame, CameraFrame):
            raise ValueError('frame must be a CameraFrame')

    @classmethod
    def assign(cls, frame):
        """Assign once at capture ingestion; retain this object for redelivery."""
        return cls(str(uuid4()), frame)

    def transformed(self, operation):
        """Start a lineage with a caller-described transformation."""
        return FrameLineage(self, ()).transformed(operation)

    def deliver(self):
        return FrameLineage(self, ()).deliver()


@dataclass(frozen=True)
class FrameLineage:
    capture: CapturedFrame
    operations: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.capture, CapturedFrame):
            raise ValueError('capture identity is required')
        if not isinstance(self.operations, tuple):
            raise ValueError('operations must be a tuple')
        for operation in self.operations:
            _id(operation, 'operation')

    def transformed(self, operation):
        _id(operation, 'operation')
        return FrameLineage(self.capture, self.operations + (operation,))

    def deliver(self):
        """Assign a fresh identity for each policy delivery event."""
        return DeliveredFrame(str(uuid4()), self)


@dataclass(frozen=True)
class DeliveredFrame:
    delivery_id: str
    lineage: FrameLineage

    def __post_init__(self):
        _id(self.delivery_id, 'delivery_id')
        if not isinstance(self.lineage, FrameLineage):
            raise ValueError('capture lineage is required')
