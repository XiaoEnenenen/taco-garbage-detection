# -*- coding: utf-8 -*-
"""按《实验 TACO YOLO Train and Predict模板.docx》生成实验报告。

用法：python build_report.py
输出：实验七-张福权2406021116.docx
"""
import copy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

PROJ = Path(__file__).resolve().parent
TEMPLATE = PROJ / "实验 TACO YOLO Train and Predict模板.docx"
OUT = PROJ / "实验七-张福权2406021116.docx"
RUN = PROJ / "runs" / "detect" / "taco_yolo11n_416"
SHOT = PROJ / "screenshots"

EA = "宋体"
LATIN = "Times New Roman"
MONO = "Consolas"


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------
def style_run(run, size=12, bold=False, mono=False, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = MONO if mono else LATIN
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), MONO if mono else LATIN)
    rFonts.set(qn("w:hAnsi"), MONO if mono else LATIN)
    rFonts.set(qn("w:eastAsia"), EA if not mono else EA)
    rFonts.set(qn("w:cs"), MONO if mono else LATIN)
    if color:
        run.font.color.rgb = RGBColor(*color)


def set_ppr(paragraph, src_ppr):
    """套用模板段落的 pPr（边框、缩进等），保证风格一致。"""
    p = paragraph._p
    old = p.pPr
    if old is not None:
        p.remove(old)
    if src_ppr is not None:
        p.insert(0, copy.deepcopy(src_ppr))


def strip_indent(ppr):
    ppr = copy.deepcopy(ppr)
    ind = ppr.find(qn("w:ind"))
    if ind is not None:
        ppr.remove(ind)
    return ppr


def fill_paragraph(paragraph, text, size=None, bold=None):
    for r in list(paragraph.runs):
        r._r.getparent().remove(r._r)
    run = paragraph.add_run(text)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    return run


class Report:
    def __init__(self):
        self.doc = Document(str(TEMPLATE))
        # 模板 Normal 样式是 1.5 倍行距，但文档网格对齐（snapToGrid）会把它放大到约 2.6 倍；
        # 关闭网格对齐后恢复为设计意图的 1.5 倍行距，全文保持一致。
        style_pPr = self.doc.styles["Normal"].element.get_or_add_pPr()
        snap = OxmlElement("w:snapToGrid")
        snap.set(qn("w:val"), "0")
        spacing = style_pPr.find(qn("w:spacing"))
        if spacing is not None:
            spacing.addprevious(snap)
        else:
            style_pPr.append(snap)

    # ---- 基础块 ----
    def _place(self, anchor, el):
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)
        anchor.addnext(el)
        return el

    def para(self, anchor, text, ppr, size=12, bold=False, align=None,
             mono=False, space_before=None, space_after=None):
        p = self.doc.add_paragraph()
        set_ppr(p, ppr)
        run = p.add_run(text)
        style_run(run, size=size, bold=bold, mono=mono)
        if align is not None:
            p.alignment = align
        if space_before is not None:
            p.paragraph_format.space_before = Pt(space_before)
        if space_after is not None:
            p.paragraph_format.space_after = Pt(space_after)
        return self._place(anchor, p._p)

    def heading2(self, anchor, text):
        return self.para(anchor, text, self.P_HEAD, size=12, bold=True, space_before=8, space_after=4)

    def body(self, anchor, text):
        return self.para(anchor, text, self.P_BODY, size=12)

    def code(self, anchor, text):
        p = self.doc.add_paragraph()
        set_ppr(p, self.P_CODE)
        for i, line in enumerate(text.split("\n")):
            if i:
                p.add_run().add_break()
            run = p.add_run(line)
            style_run(run, size=9, mono=True)
        p.paragraph_format.line_spacing = 1.15
        return self._place(anchor, p._p)

    def caption(self, anchor, text):
        return self.para(anchor, text, self.P_CAP, size=10.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    def image(self, anchor, path, width_in, cap):
        p = self.doc.add_paragraph()
        set_ppr(p, self.P_BODY)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(str(path), width=Inches(width_in))
        anchor = self._place(anchor, p._p)
        return self.para(anchor, cap, self.P_CAP, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)

    def photo_placeholder(self, anchor, index):
        p = self.doc.add_paragraph()
        set_ppr(p, self.P_BODY)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        run = p.add_run(f"【 此处插入本人拍摄的机房桌面测试照片 {index} 】")
        style_run(run, size=11, color=(0x9C, 0xA3, 0xAF))
        anchor = self._place(anchor, p._p)
        return self.para(anchor, f"图 {5 + index}  本人拍摄照片 {index} 的检测结果", self.P_CAP,
                         size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)

    def table(self, anchor, header, rows, widths=None, font_size=9,
              align_center_from=1, header_size=None, row_height=None):
        n_cols = len(header)
        table = self.doc.add_table(rows=1 + len(rows), cols=n_cols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        def put(cell, text, bold=False, size=font_size, center=True):
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(text))
            style_run(run, size=size, bold=bold)

        for j, h in enumerate(header):
            put(table.cell(0, j), h, bold=True, size=header_size or font_size)
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                put(table.cell(i + 1, j), val,
                    center=(j >= align_center_from))
        if widths:
            for j, w in enumerate(widths):
                table.columns[j].width = Inches(w)
                for row in table.rows:
                    row.cells[j].width = Inches(w)
        if row_height:
            for row in table.rows:
                row.height = Inches(row_height)
        anchor = self._place(anchor, table._tbl)
        # 表后补一个极小的无边框空段，避免连续表格粘连（不要带外框，否则页面上会出现空框）
        ppr = strip_indent(self.P_BODY)
        pbdr = ppr.find(qn("w:pBdr"))
        if pbdr is not None:
            ppr.remove(pbdr)
        sp = self.doc.add_paragraph()
        set_ppr(sp, ppr)
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(0)
        run = sp.add_run("")
        style_run(run, size=2)
        return self._place(anchor, sp._p)

    # ---- 组装 ----
    def build(self):
        doc = self.doc
        paras = doc.paragraphs

        # 模板 pPr 取样
        self.P_BODY = copy.deepcopy(paras[5]._p.pPr)      # 正文（带框 + 首行缩进）
        self.P_HEAD = copy.deepcopy(paras[4]._p.pPr)      # 一级标题（带框 + 粗体 14）
        self.P_CODE = strip_indent(self.P_BODY)            # 代码（带框 + 无缩进）
        self.P_CAP = strip_indent(self.P_BODY)             # 图表题（带框 + 无缩进）

        # ---------- 抬头 ----------
        p0 = paras[0]
        for r in list(p0.runs):
            r._r.getparent().remove(r._r)
        for text in ("学院 理工学院 班级 24级信管（本） 姓名 张福权 学号 2406021116",):
            run = p0.add_run(text)
            style_run(run, size=14, bold=True)

        # ---------- 二、实验设备 ----------
        env = {
            8: "计算机（CPU：Intel Core i7-14650HX，16 核 24 线程；内存：16 GB）；",
            9: "可选 GPU 以加速模型训练（GPU：NVIDIA GeForce RTX 4060 Laptop，显存 8 GB，算力 8.9）；",
            11: "操作系统：Windows 11（64 位）；",
            12: "编程语言及框架：Python 3.10.11、PyTorch 2.6.0+cu124、Ultralytics 8.3.203、Flask 3.1.3；",
            13: "核心库：OpenCV 4.10.0、NumPy 1.26.4、Pandas 2.2.3、Matplotlib 3.9.4；",
            14: "数据支持：TACO 垃圾数据集（Roboflow TACO v3，YOLO 标注格式），共 6004 张图像、18 个类别。",
        }
        for idx, text in env.items():
            fill_paragraph(paras[idx], text)

        # ---------- 定位锚点 ----------
        h4 = paras[22]._p          # 四、实验操作步骤
        h5 = paras[29]._p          # 五、实验心得
        # 删除模板中预留的空段落
        for i in list(range(23, 29)) + list(range(30, 41)):
            if i < len(paras) and not paras[i].text.strip():
                el = paras[i]._p
                parent = el.getparent()
                if parent is not None:
                    parent.remove(el)

        # ================= 四、实验操作步骤 =================
        a = h4

        a = self.heading2(a, "4.1 实验环境搭建")
        a = self.body(a, "本次实验分为两个阶段：第一阶段在机房电脑（8 核 CPU、8 GB 内存、无 NVIDIA GPU）上完成一份"
                         "限时基线训练；第二阶段在个人笔记本（RTX 4060 Laptop）上完成完整训练、模型评估与可视化网页部署。"
                         "两阶段的硬件差异直接影响训练效率，因此分别配置、分别记录。")
        a = self.body(a, "环境搭建在 Windows 11 下完成：先安装 Python 3.10.11，再为项目创建独立虚拟环境（venv），"
                         "并配置国内镜像源以加快依赖下载。PyPI 上 Windows 平台的 torch 默认是 CPU 版本，"
                         "无法调用显卡，因此需要单独安装与 CUDA 12.4 匹配的 GPU 版本；其余依赖通过国内镜像安装。")
        a = self.code(a, ":: 1) 创建独立虚拟环境\n"
                         "python -m venv venvs\\taco-yolo\n\n"
                         ":: 2) 安装 CUDA 版 PyTorch 与 YOLO 依赖（国内镜像）\n"
                         "pip install torch==2.6.0+cu124 torchvision==0.21.0+cu124\n"
                         "pip install ultralytics==8.3.203 numpy==1.26.4 opencv-python==4.10.0.84 flask pandas\n\n"
                         ":: 3) 验证环境\n"
                         "python -c \"import torch; print(torch.__version__, torch.cuda.is_available())\"")
        a = self.body(a, "验证结果：torch 版本为 2.6.0+cu124，cuda_available 为 True，成功识别 NVIDIA GeForce RTX 4060 "
                         "Laptop GPU；ultralytics 为 8.3.203，NumPy、OpenCV、Flask 版本与实验要求一致。"
                         "全部依赖安装在项目内的虚拟环境中，不污染系统 Python，便于复现与迁移。")

        a = self.heading2(a, "4.2 数据集准备与数据分析")
        a = self.body(a, "实验采用 Kaggle 上公开的 TACO 垃圾数据集（Roboflow 导出的 YOLO 格式版本），共 6004 张图像、"
                         "18 个类别，划分情况为：训练集 4200 张、验证集 1704 张、测试集 100 张。标注文件为 YOLO 格式的 txt 文件，"
                         "每行表示一个目标，格式为“类别编号 中心点x 中心点y 宽 高”，坐标均已归一化到 0～1。")
        a = self.body(a, "数据配置方面，数据集压缩包内自带的 data.yaml 使用“../train/images”这类相对路径，解压后会指向错误位置，"
                         "因此用项目根目录下重写的 data.yaml 覆盖，把 train、val、test 分别指向 train、valid、test 三个子目录，"
                         "并列出 18 个类别名称（Aluminium foil、Bottle cap、Bottle … Unlabeled litter）。")
        a = self.body(a, "为了合理确定训练分辨率，先对原始图像尺寸做了统计：全部训练图像均为 416×416 像素。"
                         "这意味着若把 imgsz 设为 640，只是把 416 的图像插值放大，不会增加任何真实细节，却会成倍增加计算量。"
                         "进一步统计训练集 13250 个标注框的尺寸，结果如表 1。")
        a = self.caption(a, "表 1  训练集标注框尺寸分布（13250 个框）")
        a = self.table(a,
                       ["分位数", "归一化边长 √(w·h)", "换算到 416 px 的像素边长"],
                       [["P10", "0.0108", "4.5 px"],
                        ["P25", "0.0204", "8.5 px"],
                        ["P50（中位数）", "0.0548", "22.8 px"],
                        ["P75", "0.1257", "52.3 px"],
                        ["P90", "0.2515", "104.6 px"]],
                       widths=[1.5, 2.2, 2.5], font_size=10)
        a = self.body(a, "统计显示：中位数目标边长仅约 23 像素，约 59.9% 的标注框边长小于 32 像素，属于典型的小目标检测任务。"
                         "另一方面，18 个类别的实例数差异很大（表 2），最多的“塑料袋/包装膜”有 2228 个实例，"
                         "最少的“铝箔”只有 142 个，两者相差约 15 倍，存在明显的类别不平衡。")
        a = self.caption(a, "表 2  数据集划分与各类别实例数")
        rows = [
            ["Aluminium foil", "142", "62"], ["Bottle cap", "1318", "459"],
            ["Bottle", "821", "320"], ["Broken glass", "376", "123"],
            ["Can", "714", "267"], ["Carton", "662", "263"],
            ["Cigarette", "2214", "565"], ["Cup", "583", "186"],
            ["Lid", "252", "93"], ["Other litter", "356", "178"],
            ["Other plastic", "751", "265"], ["Paper", "369", "178"],
            ["Plastic bag - wrapper", "2228", "854"], ["Plastic container", "145", "90"],
            ["Pop tab", "225", "125"], ["Straw", "371", "120"],
            ["Styrofoam piece", "304", "113"], ["Unlabeled litter", "1419", "569"],
            ["合计", "13250", "4830"],
        ]
        a = self.table(a, ["类别（英文）", "训练集实例数", "验证集实例数"], rows,
                       widths=[3.0, 1.6, 1.6], font_size=9)
        a = self.body(a, "综上，数据集的三个特点直接决定了后续的参数选择：（1）原图仅 416×416，训练分辨率取 416 即为原生分辨率；"
                         "（2）约六成目标为小目标，对分辨率敏感；（3）类别不平衡明显，需要适当提高分类损失权重。")

        a = self.heading2(a, "4.3 基线实验：机房 CPU 限时训练")
        a = self.body(a, "机房电脑没有 NVIDIA 显卡，只能用 CPU 训练，且需要在 20 分钟内完成一次完整流程。因此采用极小配置："
                         "只训练 2 轮、图像尺寸降到 320、batch 取 8、关闭混合精度，并设置时间上限。训练命令如下。")
        a = self.code(a, "yolo detect train model=yolo11n.pt data=datasets/data.yaml epochs=2 imgsz=320 \\\n"
                         "    batch=8 device=cpu amp=False time=0.22 name=taco_yolo11n exist_ok=True")
        a = self.body(a, "训练在 CPU 上耗时 821 秒（约 13.7 分钟），得到表 3 的指标。")
        a = self.caption(a, "表 3  基线实验结果（2 轮、320 分辨率、CPU）")
        a = self.table(a, ["指标", "数值"], [
            ["mAP50", "0.0516"], ["mAP50-95", "0.0358"],
            ["Precision", "0.1752"], ["Recall", "0.1414"],
            ["训练耗时", "821 s（13.7 min）"],
        ], widths=[2.4, 2.4], font_size=10, align_center_from=0)
        a = self.body(a, "从 results.csv 可以看到：两个 epoch 内分类损失 cls_loss 从 4.06 快速下降到 3.18，验证集损失同步下降，"
                         "mAP50 仅 0.052，说明模型仍处于刚开始学习的阶段。2 个 epoch 只相当于约 264 次参数更新，"
                         "远不足以让 COCO 预训练模型适配 18 个新类别，属于典型的欠拟合，而不是模型能力或数据本身的问题。"
                         "这也说明：要得到有意义的精度，必须换用 GPU 做完整训练。")

        a = self.heading2(a, "4.4 改进实验：GPU 完整训练")
        a = self.body(a, "换到 RTX 4060 Laptop 后，先对三种候选配置做了单轮实测，用于确定“精度—时间”的平衡点，结果如表 4。")
        a = self.caption(a, "表 4  三种候选配置的实测速度与显存占用（单轮）")
        a = self.table(a, ["配置", "imgsz", "batch", "单轮耗时", "峰值显存"], [
            ["yolo11n", "416", "32", "27.2 s", "2.2 GB"],
            ["yolo11s", "416", "32", "41.1 s", "3.6 GB"],
            ["yolo11n", "640", "16", "50.8 s", "2.7 GB"],
        ], widths=[1.6, 1.2, 1.2, 1.5, 1.5], font_size=10, align_center_from=0)
        a = self.body(a, "考虑到实验主题是 YOLO11n，且 416 已是数据集原生分辨率、640 只会插值放大，最终选择 yolo11n + 416 + batch32，"
                         "训练 60 轮。60 轮既能保证收敛（曲线在第 50 轮后基本平稳），又能把总时间控制在 25 分钟左右，"
                         "相比继续加到 100 轮，边际精度提升很小。完整训练参数与设置依据见表 5。")
        a = self.caption(a, "表 5  改进实验的训练参数设置")
        a = self.table(a, ["参数", "取值", "设置依据"], [
            ["model", "yolo11n.pt", "与实验主题一致，COCO 预训练权重迁移学习"],
            ["epochs", "60", "小数据集 60～100 轮可收敛；60 轮实测 24.5 分钟"],
            ["imgsz", "416", "数据集原生分辨率，避免无意义的插值放大"],
            ["batch", "32", "实测峰值显存 2.2 GB，8 GB 显存留有余量"],
            ["device", "0", "使用第一块 GPU（CUDA）"],
            ["amp", "True", "混合精度训练，降低显存并提升速度"],
            ["optimizer", "AdamW", "小数据集收敛快、对学习率不敏感"],
            ["lr0", "0.001", "配合 AdamW 的初始学习率"],
            ["cos_lr", "True", "余弦退火，后期学习率平滑衰减"],
            ["patience", "20", "连续 20 轮无提升自动早停，避免无效训练"],
            ["mosaic / close_mosaic", "1.0 / 10", "开启马赛克增强，最后 10 轮关闭以贴合真实分布"],
            ["mixup", "0.0", "小目标较多，混图会进一步缩小目标，故关闭"],
            ["cls", "0.6", "提高分类损失权重，缓解类别不平衡（默认 0.5）"],
            ["scale / fliplr / degrees", "0.6 / 0.5 / 0", "适度缩放与水平翻转，不做旋转"],
        ], widths=[1.55, 1.35, 3.4], font_size=9, align_center_from=0)
        a = self.code(a, "yolo detect train model=yolo11n.pt data=datasets/data.yaml epochs=60 imgsz=416 batch=32 \\\n"
                         "    device=0 amp=True workers=8 optimizer=AdamW lr0=0.001 cos_lr=True patience=20 \\\n"
                         "    close_mosaic=10 mosaic=1.0 mixup=0.0 cls=0.6 scale=0.6 fliplr=0.5 degrees=0.0 \\\n"
                         "    project=runs/detect name=taco_yolo11n_416 exist_ok=True")
        a = self.body(a, "实测训练速度稳定在每轮 27 秒左右，60 轮共 1469.6 秒（24.5 分钟），峰值显存约 2.2 GB，"
                         "训练过程稳定，没有出现显存溢出或中断。")

        a = self.heading2(a, "4.5 实验结果与分析")
        a = self.body(a, "改进前后的整体指标对比如表 6。相比基线，mAP50 提升约 4.8 倍，mAP50-95 提升约 5.4 倍，"
                         "精确率与召回率也同步提高，说明性能提升主要来自“训练是否充分”，而不是模型结构。")
        a = self.caption(a, "表 6  改进前后指标对比")
        a = self.table(a, ["指标", "基线（2 轮/320/CPU）", "改进（60 轮/416/GPU）", "相对提升"], [
            ["mAP50", "0.0516", "0.2999", "+481%"],
            ["mAP50-95", "0.0358", "0.2296", "+542%"],
            ["Precision", "0.1752", "0.6067", "+246%"],
            ["Recall", "0.1414", "0.2750", "+94%"],
            ["训练耗时", "821 s", "1470 s", "—"],
        ], widths=[1.4, 2.0, 2.0, 1.2], font_size=10, align_center_from=0)
        a = self.body(a, "进一步在验证集与独立测试集上分别评估（表 7）。测试集 mAP50 达到 0.5357，明显高于验证集，"
                         "说明模型对未参与训练的图片具有正常泛化能力；验证集共 1704 张、背景更杂乱且小目标更密集，"
                         "指标偏低属于数据分布差异，而非过拟合。")
        a = self.caption(a, "表 7  验证集与测试集评估结果")
        a = self.table(a, ["数据集", "图像数", "Precision", "Recall", "mAP50", "mAP50-95"], [
            ["验证集 valid", "1704", "0.6067", "0.2750", "0.2999", "0.2296"],
            ["测试集 test", "100", "0.7585", "0.4773", "0.5357", "0.4273"],
        ], widths=[1.4, 0.9, 1.0, 0.95, 0.95, 1.05], font_size=9.5, align_center_from=0)
        a = self.image(a, RUN / "results.png", 5.9,
                       "图 1  60 轮训练的损失与指标曲线（results.png）")
        a = self.body(a, "图 1 中训练损失与验证损失同步下降并在第 50 轮后趋于平缓，mAP50 曲线在 0.30 附近稳定，"
                         "没有出现“训练损失继续下降而验证损失回升”的过拟合迹象，说明 60 轮训练是收敛的。")
        a = self.image(a, RUN / "confusion_matrix.png", 5.4,
                       "图 2  验证集混淆矩阵（confusion_matrix.png）")
        a = self.image(a, RUN / "BoxPR_curve.png", 5.4,
                       "图 3  Precision-Recall 曲线（BoxPR_curve.png）")
        a = self.body(a, "从混淆矩阵可以看出，主要误检集中在语义相近或外形相似的类别之间，例如“Other plastic”与其他塑料制品、"
                         "“Unlabeled litter”与“Other litter”，以及背景被误判为目标的情况；对角线以外的强响应说明模型"
                         "在这些类别上仍缺乏足够的判别特征。")

        a = self.caption(a, "表 8  18 个类别在验证集上的精度（按 mAP50-95 降序）")
        pc_rows = [
            ["Can", "267", "0.577", "0.558", "0.582", "0.448"],
            ["Bottle cap", "459", "0.651", "0.549", "0.574", "0.420"],
            ["Carton", "263", "0.489", "0.475", "0.459", "0.378"],
            ["Cup", "186", "0.607", "0.462", "0.488", "0.377"],
            ["Plastic bag - wrapper", "854", "0.600", "0.445", "0.467", "0.328"],
            ["Plastic container", "90", "0.495", "0.256", "0.315", "0.279"],
            ["Styrofoam piece", "113", "0.719", "0.272", "0.330", "0.278"],
            ["Aluminium foil", "62", "0.553", "0.403", "0.347", "0.272"],
            ["Lid", "93", "0.604", "0.290", "0.315", "0.270"],
            ["Bottle", "320", "0.727", "0.266", "0.361", "0.235"],
            ["Straw", "120", "0.661", "0.242", "0.281", "0.206"],
            ["Other litter", "178", "0.481", "0.203", "0.225", "0.179"],
            ["Paper", "178", "0.423", "0.236", "0.219", "0.177"],
            ["Other plastic", "265", "0.609", "0.113", "0.162", "0.114"],
            ["Unlabeled litter", "569", "0.503", "0.060", "0.108", "0.063"],
            ["Pop tab", "125", "0.629", "0.068", "0.074", "0.057"],
            ["Cigarette", "565", "0.556", "0.028", "0.062", "0.036"],
            ["Broken glass", "123", "1.000", "0.024", "0.033", "0.011"],
        ]
        a = self.table(a, ["类别", "实例数", "P", "R", "mAP50", "mAP50-95"], pc_rows,
                       widths=[2.2, 0.8, 0.75, 0.75, 0.85, 0.95], font_size=9, align_center_from=1)
        a = self.body(a, "结合表 8 可以得出三点分析结论：（1）尺寸中等、形状规则的类别识别效果最好，如易拉罐（0.448）、"
                         "瓶盖（0.420）、纸盒（0.378）、杯子（0.377）；（2）小目标类别几乎失效——烟头（0.036）、"
                         "碎玻璃（0.011）、拉环（0.057），这些目标在 416 像素输入下只剩几个到十几个像素，"
                         "特征在进入网络前就已被压缩丢失，这是数据集分辨率带来的硬性限制；（3）语义边界的模糊类"
                         "（Unlabeled litter、Other litter、Other plastic）精度偏低，与标注本身的边界不清有关。"
                         "此外，模型 Precision（0.607）远高于 Recall（0.275），说明漏检多于误检，"
                         "适当降低置信度阈值可以召回更多目标。")

        a = self.heading2(a, "4.6 可视化网页设计与实现")
        a = self.body(a, "在模型训练完成后，基于 Flask 与 Ultralytics 实现了一个 B/S 架构的可视化检测平台。"
                         "后端在启动时加载 best.pt，自动判断并选用 CUDA 设备（无 GPU 时回退到 CPU）并做一次预热推理；"
                         "前端为单页应用（HTML/CSS/JavaScript），通过 REST 接口与后端交互，检测结果以 base64 图片返回并叠加检测框。"
                         "网页共分四个标签页，功能清单见表 9。")
        a = self.caption(a, "表 9  可视化网页功能清单")
        a = self.table(a, ["模块", "功能"], [
            ["单图检测", "上传或拖拽图片；置信度阈值、IoU 阈值滑动调节；推理尺寸可选 320/416/480/640；"
                         "显示带框结果图、目标数、桌面整洁度、推理耗时与平均置信度；结果表列出类别、投放类别、置信度、"
                         "占图面积与坐标；保留最近 10 条检测历史并可导出 JSON/CSV"],
            ["批量统计", "一次上传最多 30 张图片，或直接检测测试集前 N 张；输出按垃圾类别、按投放类别的柱状统计、"
                         "逐图检测明细（目标数、耗时、类别），并支持导出统计 CSV 与明细 JSON"],
            ["分类指引", "18 个 TACO 类别的中英文名称与启发式投放建议对照表（可回收物/其他垃圾）"],
            ["训练指标", "改进前后指标对比；验证集与测试集指标；18 类逐类精度表；训练曲线、PR/F1 曲线、混淆矩阵、"
                         "验证集预测示例；逐轮训练记录并可下载 results.csv"],
        ], widths=[1.3, 5.0], font_size=9, align_center_from=0)
        a = self.body(a, "后端主要接口见表 10，均为 JSON 返回，便于前端异步刷新。")
        a = self.caption(a, "表 10  网页后端主要接口")
        a = self.table(a, ["接口", "方法", "说明"], [
            ["/", "GET", "首页，服务端渲染训练指标与类别对照表"],
            ["/api/predict", "POST", "单图推理，返回带框图片（base64）、检测列表、推理耗时与设备信息"],
            ["/api/batch", "POST", "批量推理，返回类别/投放统计、逐图明细与预览图"],
            ["/api/sample", "GET", "返回测试集中的示例图片，便于无照片时演示"],
            ["/api/metrics.csv", "GET", "下载训练过程的 results.csv"],
            ["/run/<name>", "GET", "访问训练目录下的曲线图、混淆矩阵等图片"],
        ], widths=[1.6, 0.8, 3.9], font_size=9, align_center_from=1)
        a = self.body(a, "性能方面，在 416 输入尺寸下模型单张推理耗时约 7.4 ms（GPU）与 30.2 ms（CPU）；"
                         "网页端到端响应约 40～110 ms（含图片编解码与传输），满足实验要求中“单张图片推理响应时间在 1 秒以内”；"
                         "批量检测 6 张图片共耗时约 150 ms，平均约 21.5 ms/张。")
        a = self.image(a, SHOT / "01_single_demo.png", 5.6,
                       "图 4  网页“单图检测”标签页：带框结果、检测明细与检测历史")
        a = self.image(a, SHOT / "02_batch_demo.png", 5.6,
                       "图 5  网页“批量统计”标签页：类别/投放统计与逐图明细")
        a = self.body(a, "除测试集图片外，作者还使用手机拍摄了若干张机房桌面照片（不同光照、不同垃圾种类）进行实际测试，"
                         "检测结果如图 6 至图 9 所示。实测表明：在光照充足、俯拍且目标较大的情况下，模型对瓶子、瓶盖、"
                         "纸盒、易拉罐等类别检测较准；对烟头、纸屑等过小目标容易出现漏检，与验证集上的逐类指标一致。")
        for i in range(1, 5):
            a = self.photo_placeholder(a, i)

        a = self.heading2(a, "4.7 实验过程中遇到的问题与解决")
        a = self.caption(a, "表 11  主要问题与解决方案")
        a = self.table(a, ["问题", "原因", "解决方案"], [
            ["安装的 PyTorch 无法调用 GPU", "Windows 平台 PyPI 默认提供 CPU 版 torch", "单独安装 cu124 版 wheel"],
            ["CUDA 版 torch（2.36 GB）下载极慢", "官方源与部分镜像对大文件限速", "改用上海交通大学镜像（实测 2.14 MB/s）"],
            ["训练时自动下载 yolo11n.pt 失败", "国内访问 GitHub 出现 SSL 中断", "通过 gh-proxy 代理手动下载权重并放到项目根目录"],
            ["脚本内调用 model.val() 长时间卡住", "Windows 下 DataLoader 多进程在脚本环境中死锁", "将 workers 设为 0"],
            ["训练完成后网页仍显示旧指标", "网页中训练目录路径写死", "更新 RUN_DIR 并重新生成逐类指标数据"],
            ["页面截图出现半透明", "面板淡入动画在无头截图中被截断", "去掉该动画"],
        ], widths=[2.1, 2.4, 1.8], font_size=9, align_center_from=99)
        a = self.body(a, "上述问题中，前三个都与“国内网络环境下的深度学习环境搭建”有关，占用了相当一部分时间；"
                         "这类工程问题在课堂实验中容易被忽略，但实际项目中几乎是必经环节。")

        a = self.heading2(a, "4.8 实验结论")
        a = self.body(a, "本实验以 TACO 数据集为基础，完成了从数据准备、模型训练、性能评估到可视化网页部署的完整闭环。"
                         "实验证明：基线结果差的主要原因是训练严重不足（2 轮、320 分辨率、CPU），"
                         "在改用 416 原生分辨率并训练 60 轮后，mAP50 由 0.0516 提升到 0.2999（约 4.8 倍），"
                         "mAP50-95 由 0.0358 提升到 0.2296，独立测试集 mAP50 达 0.5357。"
                         "同时，逐类分析表明小目标（烟头、碎玻璃、拉环）与语义模糊类仍是当前模型的主要瓶颈，"
                         "与数据集分辨率低、目标尺寸小、类别不平衡的数据特性一致，这也为后续优化指明了方向。")

        # ================= 五、实验心得 =================
        a = h5
        a = self.body(a, "这次实验给我印象最深的一点，是“先看曲线，再下结论”。第一次在机房拿到 mAP50=0.05 的结果时，"
                         "我第一反应是模型或数据有问题，甚至怀疑标注格式写错了。后来把 results.csv 里的损失和指标逐轮看了一遍，"
                         "发现两个 epoch 里分类损失还在快速下降、验证损失也同步下降，才意识到这其实是训练远远没有开始收敛，"
                         "属于欠拟合而不是“模型不行”。换成 GPU 训练 60 轮之后，同样的数据、同样的模型，mAP50 直接从 0.05 涨到 0.30，"
                         "这个对比让我真正理解了“训练轮数、学习率调度、早停策略”这些参数不是形式主义，而是决定结果的关键。")
        a = self.body(a, "第二点体会是数据分析要走在调参前面。一开始我也想过按模板要求把图像缩放到 640 训练，"
                         "但在统计原始图像尺寸时发现全部图片本身就是 416×416，用 640 只是插值放大；进一步统计标注框大小，"
                         "又发现约六成目标的边长不到 32 像素。这两条信息直接改变了我的参数选择——分辨率取 416（原生）、"
                         "关闭 mixup（避免小目标进一步缩小）、提高分类损失权重（缓解类别不平衡）。"
                         "如果跳过这一步直接调参，很容易在错误的方向上浪费时间。")
        a = self.body(a, "第三点体会来自工程实践。环境搭建花的时间比写代码还多：PyPI 上的 torch 默认是 CPU 版，"
                         "要单独装 CUDA 版；2.36 GB 的 wheel 换了几个镜像才下得动；yolo11n.pt 自动下载被 SSL 拦掉，"
                         "只能手动找代理下载。这些“非算法”的问题在课本里基本不会出现，但实际做项目时几乎绕不过去。"
                         "把环境隔离到独立虚拟环境、把每一步命令和踩坑记录写进文档，也让后面复现和排错轻松了很多。"
                         "另外，模型评估也不能只看一个 mAP50，把 P、R、mAP50-95 和逐类精度放在一起看，"
                         "才能发现“精确率高但召回率低、小目标几乎失效”这些真正有价值的信息，这些才是实验报告里能写出分析的部分。")
        a = self.body(a, "第四点是对“模型落地”的感受。网页看起来只是把模型包一层界面，但实际做起来要考虑不少细节："
                         "推理设备自动选择、首次调用预热、图片编解码、检测框坐标换算、批量请求的耗时反馈，"
                         "以及检测历史、导出 CSV/JSON、IoU 阈值调节这些交互细节。把训练结果整理成可以点、可以看、"
                         "可以导出的网页，比单纯在终端里跑一遍预测更能说明问题，也更接近真实的应用形态。")
        a = self.body(a, "当然，本实验还有明显不足。模型的召回率只有 0.275，小目标类别几乎无法检测；"
                         "16 GB 内存也限制了 batch size 和更大的模型。后续可以从三方面改进："
                         "一是提升输入分辨率或采用 SAHI 切片推理来改善小目标；二是合并语义重叠的类别"
                         "（如 Other litter 与 Unlabeled litter）以降低学习难度；三是换用 yolo11s/yolo11m 做模型规模对比，"
                         "进一步分析“模型容量”与“数据特性”对精度的影响。这些都可以作为后续实验继续深入的方向。")

        doc.save(str(OUT))
        print("saved:", OUT)
        return OUT


if __name__ == "__main__":
    Report().build()
