export interface LineConfig {
    line_start_x: number;
    line_start_y: number;
    line_end_x: number;
    line_end_y: number;
    id: number;
    threshold: number;
    mechanism: number;
}

export interface RoiConfig {
    roi_left_up_x: number;
    roi_left_up_y: number;
    roi_right_down_x: number;
    roi_right_down_y: number
    id: number;
}

export interface StreamConfig {
    source: string;
    fps: number;
    width: number;
    height: number;
    id: number;
}

export interface VideoConfig {
    line: LineConfig;
    roiRect: RoiConfig;
    stream: StreamConfig;
}

export interface OverlayVisibility {
    trigger: boolean;
    roi: boolean;
}
