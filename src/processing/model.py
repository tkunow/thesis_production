from ultralytics import YOLO
from pathlib import Path
import shutil
from uuid import uuid4

BASE_DIR = Path(__file__).resolve().parent
BASE_MODEL = "visdrone.pt"

class PrepareModel:
    def __init__(self, name, path) -> None:
        self.base_name = name
        self.base_path = path
        self.updated_model: None | Path = None
        self.imgsz: tuple[int, int] | None = None

        self.export_path = BASE_DIR / "export"

    def get_model(self) -> str:
        if self.updated_model is None:
            return self.base_path
        else:
            return str(self.updated_model)

    def export_model(self, imgsz: tuple[int, int]) -> None:
        if Path(self.base_path).suffix.lower() != ".pt":
            raise ValueError("Das Basismodell in der DB muss eine .pt-Datei sein")

        self.export_path.mkdir(parents=True, exist_ok=True)

        model = YOLO(self.base_path)
        stride = max(32, int(model.model.stride.max()))
        imgsz = tuple((size + stride - 1) // stride * stride for size in imgsz)
        filename = self.export_path / f"{imgsz[0]}_{imgsz[1]}_{uuid4().hex}_openvino_model"
        exported_model = Path(model.export(
            format="openvino", 
            imgsz=imgsz,
            device="cpu",
            nms=False
        ))
        exported_model.rename(filename)
        self._cleanup_model()
        self.updated_model = filename
        self.imgsz = imgsz

    def _cleanup_model(self) -> None:
        if self.updated_model is not None:
            shutil.rmtree(self.updated_model)
