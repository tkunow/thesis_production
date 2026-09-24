import { useEffect, useRef, useState } from 'react';

const ENDPOINT_RADIUS = 10;
const LINE_WIDTH = 4

interface FrameCanvasProps {
    trigger: boolean;
    roi: boolean;
}

interface LineConfig {
    line_start_x: number;
    line_start_y: number;
    line_end_x: number;
    line_end_y: number;
    id: number;
    threshold: number;
}

function drawLine(context: CanvasRenderingContext2D, config: LineConfig) {
  context.beginPath();
  context.moveTo(config.line_start_x, config.line_start_y);
  context.lineTo(config.line_end_x, config.line_end_y);
  context.lineWidth = LINE_WIDTH;
  context.strokeStyle = 'green';
  context.stroke();
}

// function drawEndpointCircle(context: CanvasRenderingContext2D, canvas: HTMLCanvasElement, config: LineConfig, endpoint) {
//   const rect = canvas.getBoundingClientRect();
//   const x = endpoint === 'start' ? config.line_start_x : config.line_end_x;
//   const y = endpoint === 'start' ? config.line_start_y : config.line_end_y;

//   // Die Ellipse gleicht die CSS-Skalierung aus und erscheint als 10-Pixel-Kreis.
//   const radiusX = ENDPOINT_RADIUS * canvas.width / rect.width;
//   const radiusY = ENDPOINT_RADIUS * canvas.height / rect.height;

//   context.beginPath();
//   context.ellipse(x, y, radiusX, radiusY, 0, 0, 2 * Math.PI);
//   context.fillStyle = endpoint === 'start' ? 'blue' : 'red';
//   context.fill();
//   context.strokeStyle = 'white';
//   context.lineWidth = 2;
//   context.stroke();
// }

// function normalizeLineConfig(config) {
//   if (!config) return null;
//   return {
//     // ...config,
//     line_start_x: config.line_start_x ?? config.line_start_X,
//     line_start_y: config.line_start_y ?? config.line_start_Y,
//     line_end_x: config.line_end_x ?? config.line_end_X,
//     line_end_y: config.line_end_y ?? config.line_end_Y,
//   };
// }

// function getCanvasPosition(event, canvas) {
//   const rect = canvas.getBoundingClientRect();
//   return {
//     x: (event.clientX - rect.left) * canvas.width / rect.width,
//     y: (event.clientY - rect.top) * canvas.height / rect.height,
//   };
// }

// function findNearbyEndpoint(event, canvas, config) {
//   const rect = canvas.getBoundingClientRect();
//   const scaleX = rect.width / canvas.width;
//   const scaleY = rect.height / canvas.height;
//   const mouseX = event.clientX - rect.left;
//   const mouseY = event.clientY - rect.top;
//   const startDistance = Math.hypot(
//     mouseX - config.line_start_x * scaleX,
//     mouseY - config.line_start_y * scaleY,
//   );
//   const endDistance = Math.hypot(
//     mouseX - config.line_end_x * scaleX,
//     mouseY - config.line_end_y * scaleY,
//   );

//   if (startDistance <= ENDPOINT_RADIUS) return 'start';
//   if (endDistance <= ENDPOINT_RADIUS) return 'end';
//   return null;
// }


export default function FrameCanvas({trigger, roi} : FrameCanvasProps) {
    const [line, setLine] = useState<LineConfig | null>(null)
    const canvasRef = useRef<HTMLCanvasElement | null>(null);
    const overlayRef = useRef<{
        trigger: boolean;
        line: LineConfig | null;
    }>({ trigger, line });

    useEffect(() => {
        overlayRef.current = {trigger, line};
    }, [trigger, line]);

    useEffect(() => {
        if (!trigger) return;

        const getLineConfig = async () => {
            try {
                const response = await fetch('api/settings/triggerline', {method: 'GET'});
                if (!response.ok) throw new Error(`HTTP ${response.status}`);

                const result = await response.json();
                setLine(result);
            } catch (error) {
                console.error('Trigger Linie konnte nicht geladen werden', error);
            }
        }
        getLineConfig();

    }, [trigger]);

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

                    if (canvas.width !== bitmap.width || canvas.height !== bitmap.height) {
                        canvas.width = bitmap.width;
                        canvas.height = bitmap.height;
                    }

                    context.drawImage(bitmap, 0, 0);
                    bitmap.close();

                    // Draw TriggerLine on canvas
                    const currentOverlayLine = overlayRef.current
                    if (currentOverlayLine.trigger && currentOverlayLine.line != null)
                        drawLine(context, currentOverlayLine.line);
                }
            } finally {
                drawing = false;
            }
        };


        socket.onmessage = (event) => {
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

    return (
        <canvas
        ref={canvasRef}
        className="aspect-video h-auto w-full touch-none object-contain"
        aria-label="Bearbeiteter Kamera-Livestream"
        />
    );
}
// export default function FrameCanvas({ lineEnable, lineConfig, onLineChange }) {
//     const canvasRef = useRef(null);
//     const lineEnabledRef = useRef(lineEnable);
//     const lineConfigRef = useRef(lineConfig);
//     const nearbyPointRef = useRef(null);
//     const draggedPointRef = useRef(null);

//     useEffect(() => {
//         lineEnabledRef.current = lineEnable;
//         lineConfigRef.current = normalizeLineConfig(lineConfig);
//         if (!lineEnable) {
//             nearbyPointRef.current = null;
//             draggedPointRef.current = null;
//         }
//     }, [lineEnable, lineConfig]);

//     const handlePointerMove = (event) => {
//         const config = lineConfigRef.current;
//         if (!lineEnable || !config) return;

//         const canvas = event.currentTarget;
//         const draggedPoint = draggedPointRef.current;

//         if (draggedPoint) {
//             const position = getCanvasPosition(event, canvas);
//             const x = Math.round(Math.max(0, Math.min(position.x, canvas.width)));
//             const y = Math.round(Math.max(0, Math.min(position.y, canvas.height)));

//             lineConfigRef.current = {
//                 ...config,
//                 [`line_${draggedPoint}_x`]: x,
//                 [`line_${draggedPoint}_y`]: y,
//             };
//             nearbyPointRef.current = draggedPoint;
//             return;
//         }

//         nearbyPointRef.current = findNearbyEndpoint(event, canvas, config);
//     };

//     const handlePointerDown = (event) => {
//         if (event.button !== 0 || !lineEnabledRef.current) return;

//         const config = lineConfigRef.current;
//         if (!config) return;

//         const endpoint = findNearbyEndpoint(event, event.currentTarget, config);
//         if (!endpoint) return;

//         draggedPointRef.current = endpoint;
//         nearbyPointRef.current = endpoint;
//         event.currentTarget.setPointerCapture(event.pointerId);
//     };

//     const stopDragging = (event) => {
//         const wasDragging = draggedPointRef.current !== null;
//         draggedPointRef.current = null;
//         if (event.currentTarget.hasPointerCapture(event.pointerId)) {
//             event.currentTarget.releasePointerCapture(event.pointerId);
//         }
//         if (wasDragging && lineConfigRef.current) {
//             onLineChange({ ...lineConfigRef.current });
//         }
//     };

//     useEffect(() => {
//         const canvas = canvasRef.current;
//         const context = canvas.getContext('2d');
//         const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
//         const socket = new WebSocket(`${protocol}//${window.location.host}/ws/frames`);
//         let active = true;
//         let pendingFrame = null;
//         let drawing = false;

//         socket.binaryType = 'blob';

//         const drawLatestFrame = async () => {
//             if (drawing || !pendingFrame) return;
//             drawing = true;

//             while (active && pendingFrame) {
//                 const frame = pendingFrame;
//                 pendingFrame = null;
//                 const bitmap = await createImageBitmap(frame);

//                 if (canvas.width !== bitmap.width || canvas.height !== bitmap.height) {
//                     canvas.width = bitmap.width;
//                     canvas.height = bitmap.height;
//                 }

//                 context.drawImage(bitmap, 0, 0);
//                 bitmap.close();

//                 // draw trigger line if enabled
//                 const currentLineConfig = lineConfigRef.current;
//                 drawLine(context, currentLineConfig);
//                 if (lineEnabledRef.current && currentLineConfig) {
//                     if (nearbyPointRef.current) {
//                         drawEndpointCircle(
//                             context,
//                             canvas,
//                             currentLineConfig,
//                             nearbyPointRef.current,
//                         );
//                     }
//                 }
//             }

//             drawing = false;
//         };


//         socket.onmessage = (event) => {
//             pendingFrame = event.data;
//             drawLatestFrame().catch((error) => {
//                 drawing = false;
//                 console.error('Frame konnte nicht gezeichnet werden:', error);
//             });
//         };

//         return () => {
//             active = false;
//             pendingFrame = null;
//             socket.close();
//         };
//     }, []);

//     return (
//         <canvas
//         ref={canvasRef}
//         className="aspect-video h-auto w-full touch-none object-contain"
//         aria-label="Bearbeiteter Kamera-Livestream"
//         onPointerDown={handlePointerDown}
//         onPointerMove={handlePointerMove}
//         onPointerUp={stopDragging}
//         onPointerCancel={stopDragging}
//         onPointerLeave={() => {
//             if (!draggedPointRef.current) nearbyPointRef.current = null;
//         }}
//         />
//     );
// }
