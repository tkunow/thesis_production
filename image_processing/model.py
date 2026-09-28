from ultralytics import YOLO

class PrepareModel:
    def __init__(self, name, path) -> None:
        self.base_name = name
        self.base_path = path
        self.updated_model = None

    def get_model(self) -> str:
        if self.updated_model is None:
            return self.base_path
        else:
            return self.base_path

    def _export_model(self, imgsz: tuple[int, int]) -> None:
        model = YOLO(self.base_path)
        model.export(
            format="openvino", 
            imgsz=imgsz,
            device="cpu"
        )
