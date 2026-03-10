"""Face capture and recognition using OpenCV (no dlib). Uses LBPH from opencv-contrib-python."""
import json
from pathlib import Path
import cv2
import numpy as np


def _get_face_cascade():
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(path)
    return cascade


def _get_recognizer():
    try:
        return cv2.face.LBPHFaceRecognizer_create()
    except AttributeError:
        raise ImportError(
            "OpenCV face module not found. Install: pip install opencv-contrib-python"
        )


# Fixed size for LBPH (same in training and prediction) for better matching
FACE_SIZE = (100, 100)


class FaceService:
    def __init__(self, dataset_dir: Path, encodings_dir: Path, tolerance: float = 0.5):
        self.dataset_dir = Path(dataset_dir)
        self.encodings_dir = Path(encodings_dir)
        self.tolerance = tolerance  # unused for LBPH; kept for API compatibility
        self.dataset_dir.mkdir(parents=True, exist_ok=True)
        self.encodings_dir.mkdir(parents=True, exist_ok=True)
        self._cascade = _get_face_cascade()
        self._model_path = self.encodings_dir / "lbph_model.yml"
        self._labels_path = self.encodings_dir / "labels.json"

    def _load_labels(self):
        if not self._labels_path.exists():
            return []
        with open(self._labels_path, "r") as f:
            return json.load(f)

    def _save_labels(self, labels):
        with open(self._labels_path, "w") as f:
            json.dump(labels, f)

    def _detect_face_roi(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self._cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
        )
        if len(faces) == 0:
            return None
        x, y, w, h = faces[0]
        roi = gray[y : y + h, x : x + w]
        roi = cv2.resize(roi, FACE_SIZE)
        return roi

    def save_image(self, user_id: str, image_index: int, frame) -> str:
        user_dir = self.dataset_dir / user_id
        user_dir.mkdir(parents=True, exist_ok=True)
        path = user_dir / f"{image_index:02d}.jpg"
        cv2.imwrite(str(path), frame)
        return str(path)

    def _train_from_faces_labels(self, all_faces, all_labels, user_ids_ordered):
        if not all_faces:
            return
        recognizer = _get_recognizer()
        recognizer.train(all_faces, np.array(all_labels, dtype=np.int32))
        recognizer.save(str(self._model_path))
        self._save_labels(user_ids_ordered)

    def build_encodings_from_dataset(self, user_id: str) -> int:
        """(Re)train global LBPH model with all users. Returns number of images used for this user."""
        all_faces = []
        all_labels = []
        user_ids_ordered = []
        idx = 0
        for uid_dir in sorted(self.dataset_dir.iterdir()):
            if not uid_dir.is_dir():
                continue
            uid = uid_dir.name
            user_ids_ordered.append(uid)
            for img_path in sorted(uid_dir.glob("*.jpg")):
                img = cv2.imread(str(img_path))
                if img is None:
                    continue
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                faces = self._cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
                )
                for (x, y, w, h) in faces:
                    roi = gray[y : y + h, x : x + w]
                    roi = cv2.resize(roi, FACE_SIZE)
                    all_faces.append(roi)
                    all_labels.append(idx)
            idx += 1
        count_for_user = 0
        if user_ids_ordered:
            try:
                user_idx = user_ids_ordered.index(user_id)
                count_for_user = sum(1 for l in all_labels if l == user_idx)
            except ValueError:
                pass
        if not count_for_user and (self.dataset_dir / user_id).exists():
            count_for_user = len(list((self.dataset_dir / user_id).glob("*.jpg")))
        self._train_from_faces_labels(all_faces, all_labels, user_ids_ordered)
        return count_for_user if count_for_user > 0 else 0

    def retrain_all(self):
        """Retrain model from all current dataset folders (e.g. after deleting a user)."""
        all_faces = []
        all_labels = []
        user_ids_ordered = []
        idx = 0
        for uid_dir in sorted(self.dataset_dir.iterdir()):
            if not uid_dir.is_dir():
                continue
            uid = uid_dir.name
            user_ids_ordered.append(uid)
            for img_path in sorted(uid_dir.glob("*.jpg")):
                img = cv2.imread(str(img_path))
                if img is None:
                    continue
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                faces = self._cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
                )
                for (x, y, w, h) in faces:
                    roi = gray[y : y + h, x : x + w]
                    roi = cv2.resize(roi, FACE_SIZE)
                    all_faces.append(roi)
                    all_labels.append(idx)
            idx += 1
        self._train_from_faces_labels(all_faces, all_labels, user_ids_ordered)

    def load_encodings(self, user_id: str) -> list:
        """ API compatibility: return non-empty if user is in labels."""
        labels = self._load_labels()
        if user_id in labels:
            return ["ok"]
        return []

    def save_encodings(self, user_id: str, encodings: list) -> str:
        """ No-op for OpenCV path; training saves globally."""
        return ""

    def recognize_face(self, frame):
        """
        Find best matching user_id and confidence from frame.
        Returns (user_id, confidence) or (None, 0.0).
        """
        face_roi = self._detect_face_roi(frame)
        if face_roi is None:
            return None, 0.0
        labels = self._load_labels()
        if not labels:
            return None, 0.0
        if not self._model_path.exists():
            return None, 0.0
        recognizer = _get_recognizer()
        recognizer.read(str(self._model_path))
        label, conf = recognizer.predict(face_roi)
        if label < 0 or label >= len(labels):
            return None, 0.0
        user_id = labels[label]
        confidence = max(0, 1 - conf / 100.0)
        if conf > 85:
            return None, 0.0
        return user_id, confidence

    def get_all_known_ids(self):
        return set(self._load_labels())
