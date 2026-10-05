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
    fps: number | null;
    width: number;
    height: number;
    id: number;
}

export interface GenericModel {
    id: number;
    name: string;
    path: string;
}

export interface DetectionModel {
    id: number;
    name: string;
    path: string;
    detection_class: number;
}

export interface Settings {
    recording: boolean;
    backup_path: string;
    photo_path: string;
    loglevel: number;
    log_path: string;
    trigger_active: boolean;
    roi_active: boolean;
    current_tracker: GenericModel
    current_model: DetectionModel;
    trigger: LineConfig;
    roi: RoiConfig;
    stream: StreamConfig;
}