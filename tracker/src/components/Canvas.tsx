import { useEffect, useRef } from 'react';
import type { PointerEvent as ReactPointerEvent } from 'react';
import type { Settings, LineConfig, RoiConfig } from './types/video';

const ENDPOINT_RADIUS = 10;
const ROI_STRIDE = 32;
const LINE_WIDTH = 4

type CanvasPointerEvent = ReactPointerEvent<HTMLCanvasElement>;

type Endpoint = "start" | "end";
type RoiCorner = "top-left" | "top-right" | "bottom-left" | "bottom-right";

function getCanvasDisplayMetrics(canvas: HTMLCanvasElement) {
    const rect = canvas.getBoundingClientRect();
    const scale = Math.min(rect.width / canvas.width, rect.height / canvas.height);
    const width = canvas.width * scale;
    const height = canvas.height * scale;
    return {
        rect,
        scale,
        offsetX: (rect.width - width) / 2,
        offsetY: (rect.height - height) / 2,
    };
}


function roiCorners(roi: RoiConfig): { corner: RoiCorner; x: number; y: number }[] {
    return [
        { corner: 'top-left', x: roi.roi_left_up_x, y: roi.roi_left_up_y },
        { corner: 'top-right', x: roi.roi_right_down_x, y: roi.roi_left_up_y },
        { corner: 'bottom-left', x: roi.roi_left_up_x, y: roi.roi_right_down_y },
        { corner: 'bottom-right', x: roi.roi_right_down_x, y: roi.roi_right_down_y },
    ];
}

function findNearbyRoiCorner(event: CanvasPointerEvent, canvas: HTMLCanvasElement, roi: RoiConfig) {
    const { rect, scale, offsetX, offsetY } = getCanvasDisplayMetrics(canvas);
    return roiCorners(roi).find(({ x, y }) => Math.hypot(
        event.clientX - rect.left - offsetX - x * scale,
        event.clientY - rect.top - offsetY - y * scale,
    ) <= ENDPOINT_RADIUS)?.corner ?? null;
}

function drawRoiCorners(context: CanvasRenderingContext2D, canvas: HTMLCanvasElement, roi: RoiConfig) {
    const { scale } = getCanvasDisplayMetrics(canvas);
    if (!scale) return;
    for (const { x, y } of roiCorners(roi)) {
        context.beginPath();
        const radius = ENDPOINT_RADIUS / scale;
        context.ellipse(x, y, radius, radius, 0, 0, 2 * Math.PI);
        context.fillStyle = 'cyan';
        context.fill();
        context.strokeStyle = 'white';
        context.lineWidth = 2;
        context.stroke();
    }
}

type FrameCanvasProps = {
    config: Settings;
    visibility: { trigger: boolean; roi: boolean };
} & (
    | {
        edit: true;
        onChange: (config: Settings) => void;
    }
    | {
        edit: false;
        onChange?: never;
    }
);


function drawTriggerThreshold(context: CanvasRenderingContext2D, config: LineConfig){
    const height = Math.sqrt(Math.pow(config.line_end_x - config.line_start_x, 2) + Math.pow(config.line_end_y - config.line_start_y, 2));

    context.beginPath();
    context.fillStyle = "rgba(0,0,255,0.5)";
    context.fillRect(config.line_end_x - config.threshold, config.line_end_y, config.threshold * 2, height);
    context.stroke();
}

function drawLine(context: CanvasRenderingContext2D, config: LineConfig) {
  context.beginPath();
  context.moveTo(config.line_start_x, config.line_start_y);
  context.lineTo(config.line_end_x, config.line_end_y);
  context.lineWidth = LINE_WIDTH;
  context.strokeStyle = 'green';
  context.stroke();
}

function drawRoi(context: CanvasRenderingContext2D, config: RoiConfig) {
    context.strokeStyle = 'cyan';
    context.lineWidth = LINE_WIDTH;
    context.strokeRect(
        config.roi_left_up_x,
        config.roi_left_up_y,
        config.roi_right_down_x - config.roi_left_up_x,
        config.roi_right_down_y - config.roi_left_up_y,
    );
}

function drawEndpointCircle(context: CanvasRenderingContext2D, canvas: HTMLCanvasElement, config: LineConfig, endpoint: Endpoint) {
  const { scale } = getCanvasDisplayMetrics(canvas);
  if (!scale) return;
  const x = endpoint === 'start' ? config.line_start_x : config.line_end_x;
  const y = endpoint === 'start' ? config.line_start_y : config.line_end_y;

  // Bleibt bei object-contain und unterschiedlichen Frame-Seitenverhältnissen rund.
  const radius = ENDPOINT_RADIUS / scale;

  context.beginPath();
  context.ellipse(x, y, radius, radius, 0, 0, 2 * Math.PI);
  context.fillStyle = 'green';
  context.fill();
  context.strokeStyle = 'white';
  context.lineWidth = 2;
  context.stroke();
}

// function normalizeLineConfig(config: LineConfig) {
//   if (!config) return null;
//   return {
//     // ...config,
//     line_start_x: config.line_start_x ?? config.line_start_X,
//     line_start_y: config.line_start_y ?? config.line_start_Y,
//     line_end_x: config.line_end_x ?? config.line_end_X,
//     line_end_y: config.line_end_y ?? config.line_end_Y,
//   };
// }

function getCanvasPosition(event: CanvasPointerEvent, canvas: HTMLCanvasElement) {
  const { rect, scale, offsetX, offsetY } = getCanvasDisplayMetrics(canvas);
  return {
    x: (event.clientX - rect.left - offsetX) / scale,
    y: (event.clientY - rect.top - offsetY) / scale,
  };
}

function findNearbyEndpoint(event: CanvasPointerEvent, canvas: HTMLCanvasElement, config: LineConfig) {
  const { rect, scale, offsetX, offsetY } = getCanvasDisplayMetrics(canvas);
  if (!scale) return null;
  const mouseX = event.clientX - rect.left - offsetX;
  const mouseY = event.clientY - rect.top - offsetY;
  const startDistance = Math.hypot(
    mouseX - config.line_start_x * scale,
    mouseY - config.line_start_y * scale,
  );
  const endDistance = Math.hypot(
    mouseX - config.line_end_x * scale,
    mouseY - config.line_end_y * scale,
  );

  if (startDistance <= ENDPOINT_RADIUS) return 'start';
  if (endDistance <= ENDPOINT_RADIUS) return 'end';
  return null;
}


export default function FrameCanvas(props: FrameCanvasProps) {
    const nearbyPointRef = useRef<Endpoint | null>(null);
    const draggedPointRef = useRef<Endpoint | null>(null);
    const draggedRoiCornerRef = useRef<RoiCorner | null>(null);
    const canvasRef = useRef<HTMLCanvasElement | null>(null);
    const overlayRef = useRef(props);

    useEffect(() => {
        overlayRef.current = props;
        if (!props.edit || !props.visibility.roi) {
            draggedRoiCornerRef.current = null;
        }
        if (!props.edit || !props.visibility.trigger) {
            draggedPointRef.current = null;
            nearbyPointRef.current = null;
        }
    }, [props]);

    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return;

        const context = canvas.getContext('2d');
        if (!context) return;

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const socket = new WebSocket(`${protocol}//${window.location.host}/ws/frames`);
        let active = true;
        let pendingFrame: Blob | null = null;
        let drawing = false;

        socket.binaryType = 'blob';

        const drawLatestFrame = async () => {
            if (drawing || !pendingFrame) return;
            drawing = true;

            try {
                while (active && pendingFrame) {
                    const frame = pendingFrame;
                    pendingFrame = null;
                    const bitmap = await createImageBitmap(frame);

                    if (!active) {
                        bitmap.close();
                        return;
                    }

                    if (canvas.width !== bitmap.width || canvas.height !== bitmap.height) {
                        canvas.width = bitmap.width;
                        canvas.height = bitmap.height;
                    }

                    context.drawImage(bitmap, 0, 0);
                    bitmap.close();

                    const overlay = overlayRef.current;
                    if (overlay.visibility.roi) {
                        drawRoi(context, overlay.config.roi);
                        if (overlay.edit) drawRoiCorners(context, canvas, overlay.config.roi);
                    }
                    if (overlay.visibility.trigger) {
                        drawTriggerThreshold(context, overlay.config.trigger);
                        drawLine(context, overlay.config.trigger);
                        if (overlay.edit) {
                            drawEndpointCircle(context, canvas, overlay.config.trigger, 'start');
                            drawEndpointCircle(context, canvas, overlay.config.trigger, 'end');
                        }
                    }
                }
            } finally {
                drawing = false;
            }
        };


        socket.onmessage = (event) => {
            if (!active || !(event.data instanceof Blob)) return;
            pendingFrame = event.data;
            drawLatestFrame().catch((error) => {
                drawing = false;
                console.error('Frame konnte nicht gezeichnet werden:', error);
            });
        };

        return () => {
            active = false;
            pendingFrame = null;
            socket.close();
        };
    }, []);

    const handlePointerDown = (event: CanvasPointerEvent) => {
        if (!props.edit || event.button !== 0) return;
        const line = props.config.trigger;

        const canvas = event.currentTarget;

        const corner = props.visibility.roi
            ? findNearbyRoiCorner(event, canvas, props.config.roi) : null;

        if (corner) {
            draggedRoiCornerRef.current = corner;
            draggedPointRef.current = null;
            nearbyPointRef.current = null;
            canvas.setPointerCapture(event.pointerId);
            return;
        }
        if (!props.visibility.trigger) return;
        const endpoint = findNearbyEndpoint(event, canvas, line);
        if (!endpoint) return;

        draggedPointRef.current = endpoint;
        nearbyPointRef.current = endpoint;
        event.currentTarget.setPointerCapture(event.pointerId);
    };

    const handlePointerMove = (event: CanvasPointerEvent) => {
        if (!props.edit) return;
        const line = props.config.trigger;

        const canvas = event.currentTarget;

        const corner = draggedRoiCornerRef.current;
        if (corner && props.visibility.roi) {
            const roi = props.config.roi;
            const position = getCanvasPosition(event, canvas);
            const left = corner.endsWith('left');
            const top = corner.startsWith('top');
            const snap = (value: number, min: number, max: number) => Math.max(
                Math.ceil(min / ROI_STRIDE) * ROI_STRIDE,
                Math.min(Math.floor(max / ROI_STRIDE) * ROI_STRIDE,
                    Math.round(value / ROI_STRIDE) * ROI_STRIDE),
            );
            const minX = left ? 0 : roi.roi_left_up_x + ROI_STRIDE;
            const maxX = left ? roi.roi_right_down_x - ROI_STRIDE : canvas.width;
            const minY = top ? 0 : roi.roi_left_up_y + ROI_STRIDE;
            const maxY = top ? roi.roi_right_down_y - ROI_STRIDE : canvas.height;
            if (Math.ceil(minX / ROI_STRIDE) > Math.floor(maxX / ROI_STRIDE)
                || Math.ceil(minY / ROI_STRIDE) > Math.floor(maxY / ROI_STRIDE)) return;
            props.onChange({
                ...props.config,
                roi: {
                    ...roi,
                    [left ? 'roi_left_up_x' : 'roi_right_down_x']: snap(position.x, minX, maxX),
                    [top ? 'roi_left_up_y' : 'roi_right_down_y']: snap(position.y, minY, maxY),
                },
            });
            return;
        }
        if (!props.visibility.trigger) return;
        const draggedPoint = draggedPointRef.current;

        if (draggedPoint) {
            const position = getCanvasPosition(event, canvas);
            const x = Math.round(Math.max(0, Math.min(position.x, canvas.width)));
            const y = Math.round(Math.max(0, Math.min(position.y, canvas.height)));

            props.onChange({
                ...props.config,
                trigger: {
                    ...line,
                    [`line_${draggedPoint}_x`]: x,
                    [`line_${draggedPoint}_y`]: y,
                },
            });
            nearbyPointRef.current = draggedPoint;
            return;
        }

        nearbyPointRef.current = findNearbyEndpoint(event, canvas, line);
    };

    const stopDragging = (event: CanvasPointerEvent) => {
        draggedPointRef.current = null;
        draggedRoiCornerRef.current = null;

        if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
        }
    };

    return (
        <canvas
        ref={canvasRef}
        className="block h-full max-h-full w-full touch-none object-contain"
        aria-label="Bearbeiteter Kamera-Livestream"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={stopDragging}
        onPointerCancel={stopDragging}
        onLostPointerCapture={() => {
            draggedPointRef.current = null;
            draggedRoiCornerRef.current = null;
            nearbyPointRef.current = null;
        }}
        onPointerLeave={() => {
            if (!draggedPointRef.current) nearbyPointRef.current = null;
        }}
        />
    );
}
