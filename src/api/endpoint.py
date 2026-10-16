import asyncio
from pathlib import Path
from typing import Annotated
from time import time, monotonic
from uuid import uuid4
import logging

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from logger.logger_config import LoggerType
from controller.controller_gateway import TrackerGateway
from data_struct import (
    ControllerConfig, GenericModel, Roi, RoiConfig, Settings, Stream, DetectionModel,
    TriggerLine, VehicleCount, VehicleEvent, ControllerStatus, StatusConfig
)

LOGGER = logging.getLogger(LoggerType.ENDPOINT.value)
router = APIRouter()


def get_gateway(request: Request) -> TrackerGateway:
    gateway = request.app.state.gateway
    if gateway is None:
        LOGGER.warning("TrackerService ist nicht bereit: endpoint=%s client_ip=%s",
                       request.url.path, request.client.host if request.client else "unbekannt")
        raise HTTPException(503, "TrackerService ist nicht bereit")
    return gateway


Gateway = Annotated[TrackerGateway, Depends(get_gateway)]


async def call_gateway(method, *args):
    """Keep synchronous service/DB work outside the API event loop."""
    try:
        return await asyncio.to_thread(method, *args)
    except NotImplementedError as error:
        LOGGER.warning("Funktion ist noch nicht implementiert: operation=%s", method.__name__)
        raise HTTPException(501, "Funktion ist noch nicht implementiert") from error
    except ValueError as error:
        LOGGER.warning("Anfrage abgelehnt: operation=%s grund=%s", method.__name__, error)
        raise HTTPException(422, str(error)) from error


def require_found(value, detail, *, resource_id: int, request: Request):
    if value is None:
        LOGGER.debug("%s: resource_id=%s client_ip=%s", detail, resource_id,
                     request.client.host if request.client else "unbekannt")
        raise HTTPException(404, detail)
    return value


@router.get('/health')
async def health() -> dict:
    # Liveness only; this does not assert database or camera readiness.
    return {'status': 'ok'}


@router.get('/api/status', response_model=ControllerStatus)
async def status(gateway: Gateway) -> ControllerStatus:
    updated_frame = gateway.get_updated_frame()
    age= time() - updated_frame if updated_frame else None

    return ControllerStatus (
        status="ok",
        msg="show app status",
        ready=age is not None and age < 5,
        tracking_fps=gateway.get_tracking_fps(),
    )


@router.get('/api/vehicles', response_model=list[VehicleEvent])
async def get_vehicles(gateway: Gateway, request: Request , pageSize: int = Query(25, ge=0), startIndex: int = Query(0, ge=0)):

    result = await call_gateway(gateway.get_vehicles, pageSize, startIndex)
    LOGGER.debug("Fahrzeuge abgefragt: page_size=%s start_index=%s count=%s client_ip=%s",
                 pageSize, startIndex, len(result), request.client.host if request.client else "unbekannt")
    return result

@router.get('/api/vehicles/count', response_model=VehicleCount)
async def get_vehicle_count(gateway: Gateway, request: Request):
    result = await call_gateway(gateway.get_vehicle_count)
    LOGGER.debug("Fahrzeuganzahl abgefragt: total=%s today=%s week=%s client_ip=%s",
                 result.total, result.today, result.week,
                 request.client.host if request.client else "unbekannt")
    return result


@router.get('/api/vehicles/{vehicle_id}', response_model=VehicleEvent)
async def get_specific_vehicles(vehicle_id: int, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage Fahrzeug: vehicle_id=%s client_ip=%s", vehicle_id, client_ip)

    return require_found(await call_gateway(gateway.get_specific_vehicles, vehicle_id), 'Fahrzeug nicht gefunden', resource_id=vehicle_id, request=request)


@router.get('/api/vehicles/{vehicle_id}/image', response_class=FileResponse)
async def get_vehicle_image(vehicle_id: int, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage Bild für Fahrzeug: vehicle_id=%s client_ip=%s", vehicle_id, client_ip)

    vehicle = require_found(await call_gateway(gateway.get_specific_vehicles, vehicle_id), 'Fahrzeug nicht gefunden', resource_id=vehicle_id, request=request)
    if vehicle.photo is None:
        LOGGER.debug("Kein Bild hinterlegt: vehicle_id=%s client_ip=%s", vehicle_id, client_ip)
        raise HTTPException(404, 'Kein Bild für dieses Fahrzeug vorhanden')
    path = Path(vehicle.photo.path)
    if not await asyncio.to_thread(path.is_file):
        LOGGER.warning("Bilddatei fehlt: vehicle_id=%s path=%s client_ip=%s",
                       vehicle_id, vehicle.photo.path, client_ip)
        raise HTTPException(404, 'Bilddatei nicht gefunden')
    return FileResponse(path)


@router.get('/api/settings', response_model=Settings)
async def get_settings(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage Einstellungen: client_ip=%s", client_ip)

    return await call_gateway(gateway.get_settings)


@router.put('/api/settings/stream', response_model=Stream)
async def update_video_source(config: Stream, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    result = await call_gateway(gateway.update_video_stream, config)
    LOGGER.info("Videostream-Konfiguration geändert: width=%s height=%s fps=%s client_ip=%s",
                result.width, result.height, result.fps, client_ip)
    return result


@router.put('/api/settings/triggerline', response_model=TriggerLine)
async def update_triggerline(config: TriggerLine, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    result = await call_gateway(gateway.update_triggerline, config)
    LOGGER.info("Triggerlinie geändert: config=%s client_ip=%s", result, client_ip)
    return result


@router.post('/api/settings/triggerline/show', response_model=ControllerConfig)
async def change_trigger_show(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"

    settings = await call_gateway(gateway.get_settings)
    enabled = bool(await call_gateway(gateway.change_trigger_show, int(not settings.trigger_active)))

    LOGGER.info("Trigger-Anzeige geändert: enabled=%s client_ip=%s", enabled, client_ip)
    return ControllerConfig(status='ok', msg=f'trigger show changed to {enabled}', enabled=enabled)


@router.put('/api/settings/roi', response_model=Roi)
async def update_roi(config: RoiConfig, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    result = await call_gateway(gateway.update_roi, config)
    LOGGER.info("ROI geändert: config=%s client_ip=%s", result, client_ip)
    return result


@router.post('/api/settings/roi/show', response_model=ControllerConfig)
async def change_roi_show(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"

    settings = await call_gateway(gateway.get_settings)
    enabled = bool(await call_gateway(gateway.change_roi_show, int(not settings.roi_active)))

    LOGGER.info("ROI-Anzeige geändert: enabled=%s client_ip=%s", enabled, client_ip)
    return ControllerConfig(status='ok', msg=f'roi show changed to {enabled}', enabled=enabled)


@router.get('/api/settings/model', response_model=list[DetectionModel])
async def get_models(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    result = await call_gateway(gateway.get_models)
    LOGGER.debug("Liste abgefragt: operation=get_models count=%s client_ip=%s", len(result), client_ip)
    return result


@router.get('/api/settings/model/current', response_model=DetectionModel)
async def get_current_model(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage aktuelles Model: client_ip=%s",client_ip)

    return await call_gateway(gateway.get_current_model)


@router.get('/api/settings/model/{model_id}', response_model=DetectionModel)
async def get_specific_model(model_id: int, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage Model Informationen: model=%s client_ip=%s", model_id, client_ip)

    return require_found(await call_gateway(gateway.get_specific_model, model_id), 'Modell nicht gefunden', resource_id=model_id, request=request)

@router.post('/api/settings/model/current/{model_id}', response_model=DetectionModel)
async def change_model(gateway: Gateway, model_id: int, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"

    result = await call_gateway(gateway.set_current_model, model_id)
    LOGGER.info("Modell geändert: model_id=%s client_ip=%s", result.id, client_ip)
    return result


@router.get('/api/settings/tracker', response_model=list[GenericModel])
async def get_tracker(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    result = await call_gateway(gateway.get_tracker)
    LOGGER.debug("Liste abgefragt: operation=get_tracker count=%s client_ip=%s", len(result), client_ip)
    return result


@router.get('/api/settings/tracker/current', response_model=GenericModel)
async def get_current_tracker(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage aktueller Tracker: client_ip=%s", client_ip)

    return await call_gateway(gateway.get_current_tracker)


@router.get('/api/settings/tracker/{tracker_id}', response_model=GenericModel)
async def get_specific_tracker(tracker_id: int, gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"
    LOGGER.debug("Abfrage Tracker Information: tracker=%s client_ip=%s", tracker_id, client_ip)

    return require_found(await call_gateway(gateway.get_specific_tracker, tracker_id), 'Tracker nicht gefunden', resource_id=tracker_id, request=request)


@router.post('/api/settings/tracker/current/{tracker_id}', response_model=GenericModel)
async def change_tracker(gateway: Gateway, tracker_id: int, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"

    result = await call_gateway(gateway.set_current_tracker, tracker_id)
    LOGGER.info("Tracker geändert: tracker_id=%s client_ip=%s", result.id, client_ip)
    return result


# These service methods still contain `pass`. Do not report a successful no-op.
@router.post('/api/settings/reset')
async def reset(request: Request):
    LOGGER.warning("Funktion ist noch nicht implementiert: operation=reset endpoint=%s client_ip=%s",
                   request.url.path, request.client.host if request.client else "unbekannt")
    raise HTTPException(501, 'Reset ist noch nicht implementiert')


@router.get('/api/settings/backup')
async def show_backups(request: Request):
    LOGGER.warning("Funktion ist noch nicht implementiert: operation=show_backups endpoint=%s client_ip=%s",
                   request.url.path, request.client.host if request.client else "unbekannt")
    raise HTTPException(501, 'Backup-Abfrage ist noch nicht implementiert')


@router.post('/api/settings/backup')
async def do_backup(request: Request):
    LOGGER.warning("Funktion ist noch nicht implementiert: operation=do_backup endpoint=%s client_ip=%s",
                   request.url.path, request.client.host if request.client else "unbekannt")
    raise HTTPException(501, 'Backup ist noch nicht implementiert')


@router.post('/api/settings/backup/{backup_id}')
async def use_backup(backup_id: int, request: Request):
    LOGGER.warning("Funktion ist noch nicht implementiert: operation=use_backup endpoint=%s client_ip=%s",
                   request.url.path, request.client.host if request.client else "unbekannt")
    raise HTTPException(501, 'Backup-Wiederherstellung ist noch nicht implementiert')


@router.post('/api/settings/recording', status_code=202, response_model=ControllerConfig)
async def recording(gateway: Gateway, request: Request):
    client_ip = request.client.host if request.client else "unbekannt"

    settings = await call_gateway(gateway.get_settings)
    enabled = bool(await call_gateway(gateway.enable_recording, int(not settings.recording)))

    LOGGER.info("Aufnahme geändert: enabled=%s client_ip=%s", enabled, client_ip)
    return ControllerConfig(status='ok', msg=f'trigger show changed to {enabled}', enabled=enabled)




@router.websocket('/ws/log')
async def log_websocket(websocket: WebSocket):
    connection_id = uuid4().hex
    started = monotonic()
    close_code = None
    await websocket.accept()
    client_ip = websocket.client.host if websocket.client else "unbekannt"

    gateway: TrackerGateway | None = websocket.app.state.gateway
    if gateway is None:
        LOGGER.warning("WebSocket abgelehnt: endpoint=%s client_ip=%s connection_id=%s code=1013 grund=Service nicht bereit",
                       websocket.url.path, client_ip, connection_id)
        await websocket.close(code=1013, reason='TrackerService ist nicht bereit')
        return
    
    queue, history = gateway.subscribe_to_log()
    LOGGER.info("Log-WebSocket abonniert: endpoint=%s client_ip=%s connection_id=%s",
                websocket.url.path, client_ip, connection_id)
    try:
        for entry in history:
            await websocket.send_json(entry)
        while True:
            await websocket.send_json(await queue.get())
    except WebSocketDisconnect as error:
        close_code = error.code
    finally:
        gateway.unsubscribe_from_log(queue)
        LOGGER.info("Log-WebSocket beendet: endpoint=%s client_ip=%s connection_id=%s duration_s=%.3f close_code=%s",
                    websocket.url.path, client_ip, connection_id, monotonic() - started, close_code)

@router.websocket('/ws/frames')
async def frame_websocket(websocket: WebSocket):
    connection_id = uuid4().hex
    started = monotonic()
    close_code = None
    await websocket.accept()
    client_ip = websocket.client.host if websocket.client else "unbekannt"

    gateway: TrackerGateway | None = websocket.app.state.gateway
    if gateway is None:
        LOGGER.warning("WebSocket abgelehnt: endpoint=%s client_ip=%s connection_id=%s code=1013 grund=Service nicht bereit",
                       websocket.url.path, client_ip, connection_id)
        await websocket.close(code=1013, reason='TrackerService ist nicht bereit')
        return
    LOGGER.info("Frame-WebSocket abonniert: endpoint=%s client_ip=%s connection_id=%s",
                websocket.url.path, client_ip, connection_id)
    sequence = 0
    try:
        while True:
            frame, sequence = await gateway.next_frame(sequence)
            await websocket.send_bytes(frame)
    except WebSocketDisconnect as error:
        close_code = error.code
    finally:
        LOGGER.info("Frame-WebSocket beendet: endpoint=%s client_ip=%s connection_id=%s duration_s=%.3f close_code=%s",
                    websocket.url.path, client_ip, connection_id, monotonic() - started, close_code)


def create_app(gateway: TrackerGateway | None = None, *, lifespan=None, frontend_dir: Path | None = None) -> FastAPI:
    """The application bootstrap supplies and owns the service lifecycle."""
    app = FastAPI(title='Tracker Stream API', lifespan=lifespan)
    app.state.gateway = gateway
    app.include_router(router)

    frontend = frontend_dir if frontend_dir is not None else Path(__file__).parent / 'static'
    if frontend.exists():
        if (frontend / 'static').exists():
            app.mount('/static', StaticFiles(directory=frontend / 'static'), name='static')

        @app.get('/{path:path}', include_in_schema=False)
        async def react_app(path: str):
            requested = (frontend / path).resolve()
            if path and requested.is_relative_to(frontend.resolve()) and requested.is_file():
                return FileResponse(requested)
            return FileResponse(frontend / 'index.html')

    return app


# A bootstrap may also set app.state.gateway during its lifespan.
app = create_app()
