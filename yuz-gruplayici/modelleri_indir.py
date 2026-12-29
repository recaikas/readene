"""Derleme öncesi model dosyalarını OpenCV Model Zoo'dan alır ve doğrular. Program kendisi hiçbir şey indirmez."""
import hashlib
import os
import urllib.request

BASE = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
MODELS = {
    "face_detection_yunet/face_detection_yunet_2023mar.onnx":
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface/face_recognition_sface_2021dec.onnx":
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")


def valid(path: str, digest: str) -> bool:
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest() == digest


for name, digest in MODELS.items():
    path = os.path.join(FOLDER, os.path.basename(name))
    if not valid(path, digest):
        print("İndiriliyor:", os.path.basename(path))
        urllib.request.urlretrieve(BASE + name, path + ".part")
        if not valid(path + ".part", digest):
            raise SystemExit(f"{name}: SHA-256 uyuşmuyor, dosya kullanılmadı")
        os.replace(path + ".part", path)
    print("Doğrulandı:", os.path.basename(path))
