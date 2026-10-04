from logging import StreamHandler

from pydantic import BaseModel, Field

class StatusConfig(BaseModel):
    status: str
    msg: str

class ControllerConfig(StatusConfig):
    enabled: bool

class ControllerStatus(StatusConfig):
    ready: bool
    recording_enabled: bool
    show_trigger: bool
    show_roi: bool
    tracking_fps: float | None

class LineConfig(BaseModel):
    line_start_x: int
    line_start_y: int
    line_end_x: int
    line_end_y: int
    threshold: int
    mechanism: int

class RoiConfig(BaseModel):
    roi_left_up_x: int
    roi_left_up_y: int
    roi_right_down_x: int
    roi_right_down_y: int

class VehiclePhoto(BaseModel):
    id: int
    path: str
    date: str

class VehicleEvent(BaseModel):
    id: int
    detected_at: str
    session_id: str
    track_id: int
    vehicle_class: str
    confidence: float
    photo: VehiclePhoto | None

class VehicleCount(BaseModel):
    total: int
    today: int
    week: int

class GenericModel(BaseModel):
    id: int
    name: str
    path: str

class TriggerLine(LineConfig):
    id: int

class Roi(RoiConfig):
    id: int

class Stream(BaseModel):
    id: int
    source: str
    fps: int | None
    width: int
    height: int

class Settings(BaseModel):
    recording: bool = True
    backup_path: str
    photo_path: str
    loglevel: int
    log_path: str
    trigger_active: int
    roi_active: int
    stream: Stream
    current_model: GenericModel
    current_tracker: GenericModel
    trigger: TriggerLine
    roi: Roi

class GenericItem(BaseModel):
    id: int
    date: str
    path: str

