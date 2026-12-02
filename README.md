# TACO 垃圾目标检测（YOLO11n 训练 + Flask 可视化网页）

基于 **TACO 垃圾数据集**（Roboflow YOLO 格式，18 类、6004 张图）完成的垃圾检测实验项目：
从数据准备、模型训练、性能评估，到用 Flask 实现的 Web 可视化检测平台，形成完整闭环。

- 训练框架：Ultralytics YOLO11n（COCO 预训练迁移）
- 推理部署：Flask + OpenCV，支持 CPU / CUDA 自动选择
- 训练硬件：NVIDIA RTX 4060 Laptop（8GB），约 25 分钟完成 60 轮训练

---

## 主要结果

| 指标 | 基线（2 轮 / 320 / CPU） | 改进（60 轮 / 416 / GPU） |
|---|---|---|
| mAP50 | 0.0516 | **0.2999** |
| mAP50-95 | 0.0358 | **0.2296** |
| Precision | 0.1752 | **0.6067** |
| Recall | 0.1414 | **0.2750** |
| 训练耗时 | 821 s | 1470 s（24.5 分钟） |

独立测试集（100 张）：**mAP50 = 0.5357，mAP50-95 = 0.4273**

推理速度（416 输入）：GPU **7.4 ms/张**，CPU **30.2 ms/张**，网页端到端约 40–110 ms。

### 关键发现

1. 数据集**原图为 416×416**（Roboflow 导出时已缩放），因此训练分辨率取 416 即为原生分辨率，用 640 只是插值放大；
2. 训练集中 **约 60% 的标注框边长 < 32 px**（中位数仅 22.8 px），属于典型小目标任务，也是烟头、碎玻璃、拉环等类别精度极低的主因；
3. 18 类实例数相差约 **15 倍**（塑料袋 2228 ↔ 铝箔 142），存在明显类别不平衡。

---

## 效果展示

| 单图检测 | 批量统计 |
|---|---|
| ![单图检测](screenshots/01_single_demo.png) | ![批量统计](screenshots/02_batch_demo.png) |

| 训练指标 |
|---|
| ![训练指标](screenshots/04_train.png) |

---

## 目录结构

```
.
├─ web_app.py                     # Flask 后端：模型加载、推理接口、指标读取
├─ templates/index.html           # 前端单页应用（四个标签页）
├─ data.yaml                      # TACO 数据集配置（18 类）
├─ datasets/                      # 数据集（未包含，需自行下载）
├─ runs/detect/                   # 训练产物（未包含，训练后生成）
├─ screenshots/                   # 网页与结果截图
├─ 启动网页.bat                    # 一键启动网页（调用虚拟环境）
├─ 进入训练环境.bat                # 一键进入已激活的训练终端
├─ build_report.py                # 实验报告生成脚本（python-docx）
├─ 本地环境与重训建议.md           # 环境配置、训练参数、踩坑记录
└─ 环境配置与训练步骤.md           # 早期 CPU 环境下训练记录
```

---

## 快速开始

### 1. 环境准备

```bash
python -m venv venvs/taco-yolo
# Windows 上 PyPI 的 torch 是 CPU 版，需要 GPU 请安装 CUDA 版
pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124
pip install ultralytics==8.3.203 numpy==1.26.4 opencv-python==4.10.0.84 flask pandas
```

验证：

```bash
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
# 2.6.0+cu124 True
```

### 2. 数据集

从 Kaggle 下载 [TACO Dataset (YOLO format)](https://www.kaggle.com/datasets/vencerlanz09/taco-dataset-yolo-format)，
解压到 `datasets/`，目录结构应如下（并用仓库根目录的 `data.yaml` 覆盖压缩包内版本）：

```
datasets/
├─ data.yaml
├─ train/{images,labels}     # 4200 张
├─ valid/{images,labels}     # 1704 张
└─ test/{images,labels}      # 100 张
```

### 3. 训练

```bash
yolo detect train model=yolo11n.pt data=datasets/data.yaml \
    epochs=60 imgsz=416 batch=32 device=0 amp=True workers=8 \
    optimizer=AdamW lr0=0.001 cos_lr=True patience=20 close_mosaic=10 \
    mosaic=1.0 mixup=0.0 cls=0.6 scale=0.6 fliplr=0.5 degrees=0.0 \
    project=runs/detect name=taco_yolo11n_416 exist_ok=True
```

训练完成后生成 `runs/detect/taco_yolo11n_416/weights/best.pt`（未包含在仓库中，需自行训练）。

### 4. 评估与逐类指标

```bash
yolo detect val model=runs/detect/taco_yolo11n_416/weights/best.pt data=datasets/data.yaml imgsz=416 device=0
```

### 5. 启动可视化网页

Windows 直接双击 `启动网页.bat`，或：

```bash
python web_app.py
```

浏览器打开 <http://127.0.0.1:5000>

演示快捷入口：`/?demo=1`（自动单图演示）、`/?demo=batch`（自动批量演示）、`/#train`（训练指标页）。

---

## 网页功能

| 模块 | 功能 |
|---|---|
| 单图检测 | 上传/拖拽图片；置信度与 IoU 阈值调节；推理尺寸 320/416/480/640；带框结果图；结果表（类别、投放类别、置信度、占图面积、坐标）；检测历史与 JSON/CSV 导出 |
| 批量统计 | 最多 30 张图片或测试集前 N 张；按垃圾类别、按投放类别的柱状统计；逐图明细；统计 CSV / 明细 JSON 导出 |
| 分类指引 | 18 个 TACO 类别的中英文名称与启发式投放建议 |
| 训练指标 | 改进前后对比、验证集/测试集指标、18 类逐类精度表、训练曲线、PR/F1 曲线、混淆矩阵、逐轮记录与 CSV 下载 |

后端接口：`/api/predict`（单图）、`/api/batch`（批量）、`/api/sample`（示例图）、`/api/metrics.csv`（训练曲线）、`/run/<name>`（图表）。

---

## 说明

- 仓库**不包含**数据集、训练产物与模型权重（体积较大），也不包含含个人信息的实验报告；
- 训练与网页的详细环境配置、参数选择依据、踩坑记录见 [`本地环境与重训建议.md`](本地环境与重训建议.md)；
- 网页截图由无头浏览器生成，`screenshots/04_train.png` 为完整的训练指标页。

## 参考

- [Ultralytics YOLO11](https://docs.ultralytics.com/models/yolo11/)
- [TACO Dataset (YOLO format)](https://www.kaggle.com/datasets/vencerlanz09/taco-dataset-yolo-format)
- [TACO 原始论文](https://arxiv.org/abs/2003.06975)
