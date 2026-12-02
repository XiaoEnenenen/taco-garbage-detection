# -*- coding: utf-8 -*-
"""普洱学院理工学院机房桌面垃圾检测可视化平台。

模型：YOLO11n + TACO 18 类，按 416×416 原生分辨率训练 60 轮。
功能：单图检测 / 批量统计 / 分类指引 / 训练指标（含每类精度与测试集评估）。
"""
import base64
import csv
import io
import json
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch
from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from ultralytics import YOLO

BASE_DIR = Path(__file__).resolve().parent
RUN_DIR = BASE_DIR / "runs" / "detect" / "taco_yolo11n_416"
OLD_RUN_DIR = BASE_DIR / "runs" / "detect" / "taco_yolo11n"
MODEL_PATH = RUN_DIR / "weights" / "best.pt"
CLASS_METRICS_PATH = RUN_DIR / "class_metrics.json"
TEST_DIR = BASE_DIR / "datasets" / "test" / "images"

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
MAX_BATCH = 30
IMGSZ_DEFAULT = 416
CONF_DEFAULT = 0.25
IOU_DEFAULT = 0.45
DEVICE = "cuda:0" if torch.cuda.is_available() else "cpu"

# 训练目录里允许通过 /run/<name> 访问的图片
RUN_IMAGES = {
    "results.png",
    "results.csv",
    "confusion_matrix.png",
    "confusion_matrix_normalized.png",
    "BoxPR_curve.png",
    "BoxF1_curve.png",
    "BoxP_curve.png",
    "BoxR_curve.png",
    "labels.jpg",
    "val_batch0_pred.jpg",
    "val_batch1_pred.jpg",
    "val_batch2_pred.jpg",
    "val_batch0_labels.jpg",
    "train_batch0.jpg",
}

NAME_ZH = {
    "Aluminium foil": "铝箔",
    "Bottle cap": "瓶盖",
    "Bottle": "瓶子",
    "Broken glass": "碎玻璃",
    "Can": "易拉罐",
    "Carton": "纸盒",
    "Cigarette": "烟头",
    "Cup": "杯子",
    "Lid": "盖子",
    "Other litter": "其他垃圾",
    "Other plastic": "其他塑料",
    "Paper": "纸张",
    "Plastic bag - wrapper": "塑料袋/包装膜",
    "Plastic container": "塑料容器",
    "Pop tab": "易拉罐拉环",
    "Straw": "吸管",
    "Styrofoam piece": "泡沫塑料",
    "Unlabeled litter": "未标注垃圾",
}
DISPOSAL = {
    "Aluminium foil": "可回收物",
    "Bottle cap": "可回收物",
    "Bottle": "可回收物",
    "Broken glass": "其他垃圾",
    "Can": "可回收物",
    "Carton": "可回收物",
    "Cigarette": "其他垃圾",
    "Cup": "其他垃圾",
    "Lid": "可回收物",
    "Other litter": "其他垃圾",
    "Other plastic": "可回收物",
    "Paper": "可回收物",
    "Plastic bag - wrapper": "其他垃圾",
    "Plastic container": "可回收物",
    "Pop tab": "可回收物",
    "Straw": "其他垃圾",
    "Styrofoam piece": "其他垃圾",
    "Unlabeled litter": "其他垃圾",
}

if not MODEL_PATH.exists():
    raise SystemExit(f"未找到模型权重：{MODEL_PATH}\n请确认训练产物 runs/detect/taco_yolo11n_416/weights/best.pt 存在。")

app = Flask(__name__)
model = YOLO(str(MODEL_PATH))

# 预热推理：GPU 首次调用有 CUDA 初始化开销，先跑一张空图避免首次点击变慢
try:
    model.predict(
        np.zeros((IMGSZ_DEFAULT, IMGSZ_DEFAULT, 3), dtype=np.uint8),
        imgsz=IMGSZ_DEFAULT,
        device=DEVICE,
        conf=0.99,
        verbose=False,
    )
except Exception as exc:  # noqa: BLE001
    print(f"[warn] {DEVICE} 预热失败，回退 CPU：{exc}")
    DEVICE = "cpu"


# ----------------------------------------------------------------------------
# 指标读取
# ----------------------------------------------------------------------------
def _read_rows(csv_path):
    if not csv_path.exists():
        return []
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _last_cards(rows):
    last = rows[-1] if rows else {}
    return {
        "epochs": len(rows),
        "mAP50": last.get("metrics/mAP50(B)", "-"),
        "mAP50_95": last.get("metrics/mAP50-95(B)", "-"),
        "precision": last.get("metrics/precision(B)", "-"),
        "recall": last.get("metrics/recall(B)", "-"),
        "time_s": last.get("time", "-"),
        "best_mAP50": max((float(r["metrics/mAP50(B)"]) for r in rows), default=None),
    }


def _pct(old, new):
    try:
        old_f, new_f = float(old), float(new)
        if old_f <= 0:
            return None
        return round((new_f - old_f) / old_f * 100, 1)
    except (TypeError, ValueError):
        return None


def read_metrics():
    rows = _read_rows(RUN_DIR / "results.csv")
    cards = _last_cards(rows)
    old_cards = _last_cards(_read_rows(OLD_RUN_DIR / "results.csv"))
    compare = [
        {"label": "mAP50", "old": old_cards["mAP50"], "new": cards["mAP50"]},
        {"label": "mAP50-95", "old": old_cards["mAP50_95"], "new": cards["mAP50_95"]},
        {"label": "Precision", "old": old_cards["precision"], "new": cards["precision"]},
        {"label": "Recall", "old": old_cards["recall"], "new": cards["recall"]},
    ]
    for item in compare:
        item["gain"] = _pct(item["old"], item["new"])
    return rows, cards, old_cards, compare


def read_class_metrics():
    if not CLASS_METRICS_PATH.exists():
        return {}
    try:
        return json.loads(CLASS_METRICS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def build_class_map():
    items = []
    for idx, en in model.names.items():
        items.append(
            {
                "id": int(idx),
                "en": en,
                "zh": NAME_ZH.get(en, en),
                "disposal": DISPOSAL.get(en, "其他垃圾"),
            }
        )
    return items


# ----------------------------------------------------------------------------
# 推理
# ----------------------------------------------------------------------------
def decode_upload(file_storage):
    data = file_storage.read()
    if not data:
        return None
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def encode_img(img_bgr):
    ok, buf = cv2.imencode(".jpg", img_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


def infer(img_bgr, conf=CONF_DEFAULT, imgsz=IMGSZ_DEFAULT, iou=IOU_DEFAULT):
    """返回 (带框图, 检测列表, 耗时毫秒)。"""
    t0 = time.perf_counter()
    result = model.predict(
        source=img_bgr,
        conf=conf,
        iou=iou,
        imgsz=imgsz,
        device=DEVICE,
        verbose=False,
    )[0]
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    detections = []
    if result.boxes is not None:
        for box in result.boxes:
            cls_id = int(box.cls[0].item())
            en = model.names[cls_id]
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            detections.append(
                {
                    "class_id": cls_id,
                    "class_en": en,
                    "class_zh": NAME_ZH.get(en, en),
                    "disposal": DISPOSAL.get(en, "其他垃圾"),
                    "confidence": round(float(box.conf[0].item()), 3),
                    "box": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    "area": round(max(0.0, (x2 - x1) * (y2 - y1)) / (img_bgr.shape[0] * img_bgr.shape[1]) * 100, 2),
                }
            )
    detections.sort(key=lambda d: -d["confidence"])
    return result.plot(), detections, elapsed_ms


def summarize(detections):
    class_counts = Counter(d["class_zh"] for d in detections)
    disposal_counts = Counter(d["disposal"] for d in detections)
    # 桌面整洁度：启发式评分，只用于演示，不是严谨指标
    score = 100 if not detections else max(0, 100 - 8 * len(detections))
    return {
        "total": len(detections),
        "score": score,
        "avg_conf": round(sum(d["confidence"] for d in detections) / len(detections), 3) if detections else 0,
        "class_counts": dict(class_counts),
        "disposal_counts": dict(disposal_counts),
    }


def _parse_params(form):
    conf = min(max(float(form.get("conf", CONF_DEFAULT)), 0.01), 0.99)
    iou = min(max(float(form.get("iou", IOU_DEFAULT)), 0.05), 0.95)
    imgsz = int(form.get("imgsz", IMGSZ_DEFAULT))
    if imgsz not in (320, 416, 480, 640):
        imgsz = IMGSZ_DEFAULT
    return conf, iou, imgsz


# ----------------------------------------------------------------------------
# 路由
# ----------------------------------------------------------------------------
@app.route("/")
def index():
    rows, cards, old_cards, compare = read_metrics()
    metrics = read_class_metrics()
    per_class = sorted(
        metrics.get("val", {}).get("per_class", []),
        key=lambda c: c.get("map50_95", 0),
        reverse=True,
    )
    return render_template(
        "index.html",
        cards=cards,
        old_cards=old_cards,
        compare=compare,
        rows=rows,
        per_class=per_class,
        metrics=metrics,
        class_map=build_class_map(),
        device=DEVICE,
        imgsz=IMGSZ_DEFAULT,
        conf=CONF_DEFAULT,
        iou=IOU_DEFAULT,
        model_name=MODEL_PATH.name,
    )


@app.route("/api/predict", methods=["POST"])
def api_predict():
    upload = request.files.get("image")
    if upload is None:
        return jsonify(error="未收到图片"), 400
    img = decode_upload(upload)
    if img is None:
        return jsonify(error="图片无法读取，请换一张 JPG/PNG 图片"), 400
    try:
        conf, iou, imgsz = _parse_params(request.form)
        annotated, detections, elapsed_ms = infer(img, conf, imgsz, iou)
        return jsonify(
            image=encode_img(annotated),
            detections=detections,
            summary=summarize(detections),
            elapsed_ms=elapsed_ms,
            device=DEVICE,
            imgsz=imgsz,
            conf=conf,
            iou=iou,
            image_size=[img.shape[1], img.shape[0]],
        )
    except Exception as exc:  # noqa: BLE001 - 需要把异常显示到网页
        return jsonify(error=f"推理失败：{exc}"), 500


@app.route("/api/batch", methods=["POST"])
def api_batch():
    source = request.form.get("source", "upload")
    try:
        conf, iou, imgsz = _parse_params(request.form)
        limit = max(1, min(MAX_BATCH, int(request.form.get("limit", 20))))
    except ValueError:
        return jsonify(error="参数格式错误"), 400

    images = []
    if source == "testset":
        paths = sorted(p for p in TEST_DIR.iterdir() if p.suffix.lower() in ALLOWED_EXT)[:limit]
        for path in paths:
            img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                images.append((path.name, img))
        if not images:
            return jsonify(error="测试集中没有可用图片"), 400
    else:
        uploads = request.files.getlist("images")[:MAX_BATCH]
        for upload in uploads:
            img = decode_upload(upload)
            if img is not None:
                images.append((upload.filename or "image", img))
        if not images:
            return jsonify(error="没有收到可用图片"), 400

    t0 = time.perf_counter()
    all_detections = []
    per_image = []
    preview = ""
    for name, img in images:
        annotated, detections, elapsed_ms = infer(img, conf, imgsz, iou)
        if not preview:
            preview = encode_img(annotated)
        all_detections.extend(detections)
        per_image.append(
            {
                "name": name,
                "count": len(detections),
                "elapsed_ms": elapsed_ms,
                "classes": [d["class_zh"] for d in detections],
                "disposal": [d["disposal"] for d in detections],
            }
        )
    total_ms = round((time.perf_counter() - t0) * 1000, 1)

    return jsonify(
        total_images=len(images),
        total_detections=len(all_detections),
        elapsed_ms=total_ms,
        avg_ms=round(total_ms / len(images), 1),
        device=DEVICE,
        conf=conf,
        iou=iou,
        imgsz=imgsz,
        class_counts=dict(Counter(d["class_zh"] for d in all_detections)),
        disposal_counts=dict(Counter(d["disposal"] for d in all_detections)),
        per_image=per_image,
        preview=preview,
    )


@app.route("/api/sample")
def api_sample():
    """从测试集里返回一张图片，方便没有现成照片时演示。可用 ?name=xxx.jpg 指定。"""
    import random

    paths = sorted(p for p in TEST_DIR.iterdir() if p.suffix.lower() in ALLOWED_EXT)
    if not paths:
        return jsonify(error="测试集中没有可用图片"), 404
    want = request.args.get("name")
    if want:
        candidate = TEST_DIR / Path(want).name
        if candidate.exists() and candidate.suffix.lower() in ALLOWED_EXT:
            return send_from_directory(str(TEST_DIR), candidate.name)
    return send_from_directory(str(TEST_DIR), random.choice(paths).name)


@app.route("/api/metrics.csv")
def api_metrics_csv():
    """把训练曲线 CSV 原样提供给前端下载。"""
    path = RUN_DIR / "results.csv"
    if not path.exists():
        abort(404)
    return send_from_directory(str(RUN_DIR), "results.csv", as_attachment=True)


@app.route("/run/<name>")
def run_image(name):
    if name not in RUN_IMAGES:
        abort(404)
    return send_from_directory(str(RUN_DIR), name)


if __name__ == "__main__":
    print(f"[info] 模型：{MODEL_PATH}")
    print(f"[info] 设备：{DEVICE}　默认 imgsz={IMGSZ_DEFAULT} conf={CONF_DEFAULT} iou={IOU_DEFAULT}")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
