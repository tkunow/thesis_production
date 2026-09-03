import { useEffect, useRef } from 'react';

function drawLine(context, config) {
  context.beginPath();
  context.moveTo(config.line_start_x, config.line_start_y);
  context.lineTo(config.line_end_x, config.line_end_y);
  context.lineWidth = config.line_width;
  context.strokeStyle = 'green';
  context.stroke();
}

export default function FrameCanvas({ lineEnable, lineConfig}) {
    const canvasRef = useRef(null);
    const lineEnabledRef = useRef(lineEnable);
    const lineConfigRef = useRef(lineConfig);
    const radius = 10;

    useEffect(() => {
        lineEnabledRef.current = lineEnable;
        lineConfigRef.current = lineConfig;
    }, [lineEnable, lineConfig]);

    const handleMouseMove = (event) => {
        if (!lineEnable) return;

        const canvas = event.currentTarget;
        const context = canvas.getContext('2d');
        const rect = canvas.getBoundingClientRect();

        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;

        if (lineConfigRef.current.line_start_x >= x - radius &&
            lineConfigRef.current.line_start_x <= x + radius &&
            lineConfigRef.current.line_start_y >= y - radius &&
            lineConfigRef.current.line_start_y <= y + radius
            ) {
            console.log('Mouse is near the start of the line');

            context.beginPath();
            context.arc(x, y, radius, 0, 2 * Math.PI);
            context.fillStyle = "blue";
            context.fill();
            context.stroke();

        } else if (lineConfigRef.current.line_end_x >= x - radius &&
            lineConfigRef.current.line_end_x <= x + radius && 
            lineConfigRef.current.line_end_y >= y - radius && 
            lineConfigRef.current.line_end_y <= y + radius
            ) {
            console.log('Mouse is near the end of the line');

            context.beginPath();
            context.arc(x, y, radius, 0, 2 * Math.PI);
            context.fillStyle = "red";
            context.fill();
            context.stroke();
        }
    }

    useEffect(() => {
        const canvas = canvasRef.current;
        const context = canvas.getContext('2d');
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const socket = new WebSocket(`${protocol}//${window.location.host}/ws/frames`);
        let active = true;
        let pendingFrame = null;
        let drawing = false;

        socket.binaryType = 'blob';

        const drawLatestFrame = async () => {
            if (drawing || !pendingFrame) return;
            drawing = true;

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

                // draw trigger line if enabled
                const currentLineConfig = lineConfigRef.current;
                if (lineEnabledRef.current && currentLineConfig) {
                    drawLine(context, currentLineConfig);
                }
            }

            drawing = false;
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
        className="aspect-video h-auto w-full object-contain"
        aria-label="Bearbeiteter Kamera-Livestream"
        onMouseMove={handleMouseMove}
        />
    );
}
