from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class DeviceInstanceResolutionRequest(_message.Message):
    __slots__ = ("device_slug", "device_instance_version")
    DEVICE_SLUG_FIELD_NUMBER: _ClassVar[int]
    DEVICE_INSTANCE_VERSION_FIELD_NUMBER: _ClassVar[int]
    device_slug: str
    device_instance_version: int
    def __init__(self, device_slug: _Optional[str] = ..., device_instance_version: _Optional[int] = ...) -> None: ...

class DeviceInstanceResolutionResponse(_message.Message):
    __slots__ = ("device_id", "device_instance_id")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    DEVICE_INSTANCE_ID_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    device_instance_id: str
    def __init__(self, device_id: _Optional[str] = ..., device_instance_id: _Optional[str] = ...) -> None: ...
