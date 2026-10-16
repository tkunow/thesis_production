from threading import RLock
from typing import Any, Callable, TypeVar
import asyncio

from controller.controller_gateway import TrackerGateway
from controller.frame_store import FrameStore
from logger.logger_config_gateway import StreamLoggerGateway
from processing.processing_controller import ProcessingController
from database.db_gateway import DBFrontendGateway
from data_struct import GenericItem, GenericModel, Roi, RoiConfig, Settings, Stream, TriggerLine, VehicleCount, VehicleEvent, DetectionModel

Result = TypeVar("Result")


class TrackerService(TrackerGateway):
    def __init__(
            self,
            database: DBFrontendGateway,
            process_controller: ProcessingController,
            frame_store: FrameStore,
            log_handler: StreamLoggerGateway
    ) -> None:
        self._database = database
        self._process_controller = process_controller
        self._frame_store = frame_store
        self._log_handler = log_handler
        self._settings_lock = RLock()

    def _update_settings(self, save: Callable[[], Result], restore: Callable[[], Any], previous: Settings) -> Result:
        """Apply persisted settings; attempt to restore both states on failure.

        Callers hold _settings_lock. Database and processing are not a shared
        transaction; a failed recovery is reported explicitly.
        """
        result = save()
        try:
            self._process_controller.apply_settings(self._database.get_settings())
        except Exception:
            try:
                restore()
                self._process_controller.apply_settings(previous)
            except Exception as recovery_error:
                raise RuntimeError("Einstellungen konnten nicht wiederhergestellt werden") from recovery_error
            raise
        return result

    def get_vehicles(self, pageSize: int = 0, startIndex: int = 0) -> list[VehicleEvent]:
        return self._database.get_vehicle_events(pageSize, startIndex)

    def get_vehicle_count(self) -> VehicleCount:
        return self._database.get_vehicle_count()

    def get_specific_vehicles(self, vehicle_id: int) -> VehicleEvent | None:
        return self._database.get_specific_vehicle_event(vehicle_id)

    def get_settings(self) -> Settings:
        with self._settings_lock:
            return self._database.get_settings()

    def update_video_stream(self, config: Stream) -> Stream:
        with self._settings_lock:
            previous = self._database.get_settings()
            return self._update_settings(
                lambda: self._database.set_stream_config(config),
                lambda: self._database.set_stream_config(previous.stream),
                previous,
            )

    def update_triggerline(self, config: TriggerLine) -> TriggerLine:
        with self._settings_lock:
            previous = self._database.get_settings()
            return self._update_settings(
                lambda: self._database.set_triggerline(config),
                lambda: self._database.set_triggerline(previous.trigger),
                previous,
            )

    def change_trigger_show(self, active: int) -> int:
        with self._settings_lock:
            if active not in (0, 1):
                raise ValueError("active muss 0 oder 1 sein")
            self._database.set_trigger_show(active)
            return active

    def update_roi(self, config: RoiConfig) -> Roi:
        with self._settings_lock:
            previous = self._database.get_settings()
            return self._update_settings(
                lambda: self._database.set_roi(config),
                lambda: self._database.set_roi(previous.roi),
                previous,
            )

    def change_roi_show(self, active: int) -> int:
        with self._settings_lock:
            if active not in (0, 1):
                raise ValueError("active muss 0 oder 1 sein")
            self._database.set_roi_show(active)
            return active

    def get_models(self) -> list[DetectionModel]:
        return self._database.get_models()

    def get_current_model(self) -> DetectionModel:
        return self._database.get_current_model()

    def get_specific_model(self, model_id: int) -> DetectionModel | None:
        return self._database.get_specific_model(model_id)

    def set_current_model(self, model_id) -> DetectionModel:
        with self._settings_lock:
            previous = self._database.get_settings()
            return self._update_settings(
                lambda: self._database.set_model(model_id),
                lambda: self._database.set_model(previous.current_model.id),
                previous,
            )

    def get_tracker(self) -> list[GenericModel]:
        return self._database.get_trackers()

    def get_current_tracker(self) -> GenericModel:
        return self._database.get_current_tracker()

    def get_specific_tracker(self, tracking_id: int) -> GenericModel | None:
        return self._database.get_specific_tracker(tracking_id)

    def set_current_tracker(self, tracker_id) -> GenericModel:
        with self._settings_lock:
            previous = self._database.get_settings()
            return self._update_settings(
                lambda: self._database.set_tracker(tracker_id),
                lambda: self._database.set_tracker(previous.current_tracker.id),
                previous,
            )

    def get_tracking_fps(self) -> float | None:
        return self._process_controller.get_tracking_fps()

    def reset(self) -> None:
        pass

    def get_backups(self) -> list[GenericItem]:
        pass

    def do_backup(self) -> None:
        pass

    def use_backup(self, backup_id: int) -> None:
        pass

    def enable_recording(self, activate: int) -> int:
        with self._settings_lock:
            previous = self._database.get_settings()
            self._update_settings(
                lambda: self._database.set_recording_setting(activate),
                lambda: self._database.set_recording_setting(int(previous.recording)),
                previous,
            )
        return activate

    def subscribe_to_log(self) -> tuple[asyncio.Queue, list[dict]]:
        return self._log_handler.subscribe()

    def unsubscribe_from_log(self, queue: asyncio.Queue) -> None:
        self._log_handler.unsubscribe(queue)

    async def next_frame(self, sequence: int) -> tuple[bytes, int]:
        return await self._frame_store.next_frame(sequence)

    def get_updated_frame(self) -> float | None:
        return self._frame_store.updated_at
