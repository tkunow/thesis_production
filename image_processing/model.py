from ultralytics import YOLO
from pathlib import Path
import shutil

BASE_DIR = Path(__file__).resolve().parent
BASE_MODEL = "visdrone.pt"

class PrepareModel:
    def __init__(self, name, path) -> None:
        self.base_name = name
        self.base_path = path
        self.updated_model: None | Path = None

        self.export_path = BASE_DIR / "export"

    def get_model(self) -> str:
        if self.updated_model is None:
            return self.base_path
        else:
            return str(self.updated_model)

    def export_model(self, imgsz: tuple[int, int]) -> None:
        self._cleanup_model()

        self.export_path.mkdir(parents=True, exist_ok=True)
        filename = str(self.export_path / f"openvino_{imgsz[0]}_{imgsz[1]}")

        model = YOLO(self.base_path)
        self.updated_model = Path(model.export(
            format="openvino", 
            imgsz=imgsz,
            device="cpu",
        ))
        self.updated_model.rename(filename)

    def _cleanup_model(self) -> None:
        if self.updated_model is not None:
            shutil.rmtree(self.updated_model)
