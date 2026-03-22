# import evaluate
# import random
# import numpy as np
# import torch
# import matplotlib.pyplot as plt
# import matplotlib.patches as mpatches
# import requests
# import warnings
# warnings.filterwarnings("ignore")

# from PIL import Image
# from io import BytesIO
# from pathlib import Path
# from collections import Counter

# from datasets import load_dataset, DatasetDict
# from transformers import (
#     ViTImageProcessor,
#     ViTForImageClassification,
#     TrainingArguments,
#     Trainer,
#     EarlyStoppingCallback
# )
# from torchvision.transforms import (
#     CenterCrop, Compose, Normalize, RandomHorizontalFlip,
#     RandomVerticalFlip, RandomRotation, RandomResizedCrop,
#     ColorJitter, GaussianBlur, RandomPerspective, ToTensor, Resize
# )
# from torch.utils.data import DataLoader
# from sklearn.metrics import classification_report, confusion_matrix, ConfusionMatrixDisplay
# !pip install -q transformers accelerate evaluate timm
# !pip install -q datasets scikit-learn matplotlib requests Pillow

# from google.colab import drive
# drive.mount('/content/drive')
# !cp "/content/datasets/plantvillage.zip" /content/
# !cp "/content/datasets/a.zip"     /content/
# import zipfile, os
#   # ← change if your filename differs
# PLANTDOC_ZIP     = "/content/datasets/Plantdocs.zip"        # ← change if your filename differs
# PLANTDOC_DIR     = "/content/datasets/PlantDoc-Dataset"
# PD_TRAIN_ROOT = "/content/datasets/PlantDoc-Dataset/train"              # adjust if needed
# PD_TEST_ROOT  = "/content/datasets/PlantDoc-Dataset/test"               # adjust if needed

# def set_seed(seed=42):
#     random.seed(seed)
#     np.random.seed(seed)
#     torch.manual_seed(seed)
#     torch.cuda.manual_seed_all(seed)
#     os.environ["PYTHONHASHSEED"] = str(seed)

# set_seed(42)

# device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
# print(f"✅ Device : {device}")
# if torch.cuda.is_available():
#     print(f"   GPU   : {torch.cuda.get_device_name(0)}")
#     print(f"   VRAM  : {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")


# #loading
# print(f"\n📦 Loading PlantVillage from: {PV_DATA_ROOT}")

# pv_dataset = load_dataset(
#     "imagefolder",
#     data_dir=PV_DATA_ROOT,
#     split="train"       # loads everything as one split
# )

# print(f"✅ PlantVillage loaded")
# print(f"   Total images : {len(pv_dataset)}")
# print(f"   Num classes  : {pv_dataset.features['label'].num_classes}")
# print(f"   Classes      : {pv_dataset.features['label'].names[:5]} ... (first 5 shown)")

# #Splitting the dataset
# print(f"\n📦 Loading PlantDoc ...")

# # If PlantDoc has train/test folders:
# try:
#     pd_dataset = load_dataset(
#         "imagefolder",
#         data_dir=PLANTDOC_DIR,   # auto-detects train/test subfolders
#     )
#     print(f"✅ PlantDoc loaded with pre-split folders")
#     print(f"   Train images : {len(pd_dataset['train'])}")
#     print(f"   Test images  : {len(pd_dataset['test'])}")
#     print(f"   Num classes  : {pd_dataset['train'].features['label'].num_classes}")
#     PD_HAS_SPLIT = True
# except Exception:
#     # Fallback: load as single split and split manually
#     pd_dataset_raw = load_dataset(
#         "imagefolder",
#         data_dir=PD_DATA_ROOT,
#         split="train"
#     )
#     print(f"✅ PlantDoc loaded as flat folder")
#     print(f"   Total images : {len(pd_dataset_raw)}")
#     PD_HAS_SPLIT = False

#     #Visualize classes
#     def plot_class_distribution(dataset, title, class_names):
#     labels = [class_names[s['label']] for s in dataset]
#     counts = Counter(labels)
#     sorted_items = sorted(counts.items(), key=lambda x: -x[1])
#     names  = [x[0].replace("___", "\n").replace("_", " ") for x in sorted_items]
#     values = [x[1] for x in sorted_items]

#     fig, ax = plt.subplots(figsize=(max(12, len(names) * 0.5), 5))
#     bars = ax.bar(names, values, color='steelblue', edgecolor='white')
#     ax.set_title(title, fontsize=13, fontweight='bold')
#     ax.set_ylabel("Image Count")
#     ax.set_xticks(range(len(names)))
#     ax.set_xticklabels(names, rotation=45, ha='right', fontsize=7)
#     ax.grid(axis='y', alpha=0.3)
#     for bar, v in zip(bars, values):
#         ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5,
#                 str(v), ha='center', fontsize=6)
#     plt.tight_layout()
#     fname = title.replace(" ", "_") + ".png"
#     plt.savefig(fname, dpi=150, bbox_inches='tight')
#     plt.show()
#     print(f"   Saved: {fname}")

# pv_class_names = pv_dataset.features['label'].names
# plot_class_distribution(pv_dataset, "PlantVillage Class Distribution", pv_class_names)

# print("\n✂️  Splitting PlantVillage ...")

# pv_train_test = pv_dataset.train_test_split(test_size=0.15, seed=42)
# pv_train_val  = pv_train_test['train'].train_test_split(test_size=0.15, seed=42)

# pv_splits = DatasetDict({
#     'train': pv_train_val['train'],
#     'val'  : pv_train_val['test'],
#     'test' : pv_train_test['test']
# })

# print(f"   Train : {len(pv_splits['train'])} images")
# print(f"   Val   : {len(pv_splits['val'])}   images")
# print(f"   Test  : {len(pv_splits['test'])}  images")

# pv_num_classes = len(pv_class_names)
# pv_id2label    = {i: n for i, n in enumerate(pv_class_names)}
# pv_label2id    = {n: i for i, n in pv_id2label.items()}
# print(f"   Classes: {pv_num_classes}")

# #Compute class weights for PlantVillage

# from sklearn.utils.class_weight import compute_class_weight

# pv_train_labels          = [s['label'] for s in pv_splits['train']]
# pv_class_weights         = compute_class_weight(
#     class_weight='balanced',
#     classes=np.arange(pv_num_classes),
#     y=pv_train_labels
# )
# pv_class_weights_tensor  = torch.tensor(pv_class_weights, dtype=torch.float).to(device)

# print(f"\n⚖️  PlantVillage class weights (top 5 most imbalanced):")
# weight_dict    = {pv_class_names[i]: round(w, 3) for i, w in enumerate(pv_class_weights)}
# sorted_weights = sorted(weight_dict.items(), key=lambda x: x[1], reverse=True)
# for name, w in sorted_weights[:5]:
#     print(f"   {name:<45} weight = {w}")
# print(f"   ... ({pv_num_classes} classes total)")

# # Visualise weight distribution
# fig, ax = plt.subplots(figsize=(max(12, pv_num_classes * 0.4), 4))
# short_names = [n.replace("___", "\n")[:18] for n in pv_class_names]
# ax.bar(short_names, pv_class_weights,
#        color=['#e74c3c' if w > 1.5 else '#3498db' for w in pv_class_weights])
# ax.axhline(1.0, color='grey', linestyle='--', linewidth=1, label='Balanced = 1.0')
# ax.set_title("PlantVillage Class Weights  (red = underrepresented)", fontweight='bold')
# ax.set_ylabel("Weight"); ax.set_xticks(range(len(short_names)))
# ax.set_xticklabels(short_names, rotation=45, ha='right', fontsize=6)
# ax.legend(); plt.tight_layout()
# plt.savefig("pv_class_weights.png", dpi=150, bbox_inches='tight')
# plt.show()

# #Splitting the dataset for plantdocs
# from sklearn.utils.class_weight import compute_class_weight
# print("\n✂️  Splitting PlantDoc ...")

# if PD_HAS_SPLIT:
#     pd_train_val = pd_dataset['train'].train_test_split(test_size=0.15, seed=42)
#     pd_splits    = DatasetDict({
#         'train': pd_train_val['train'],
#         'val'  : pd_train_val['test'],
#         'test' : pd_dataset['test']
#     })
# else:
#     pd_train_test = pd_dataset_raw.train_test_split(test_size=0.15, seed=42)
#     pd_train_val  = pd_train_test['train'].train_test_split(test_size=0.15, seed=42)
#     pd_splits     = DatasetDict({
#         'train': pd_train_val['train'],
#         'val'  : pd_train_val['test'],
#         'test' : pd_train_test['test']
#     })

# pd_class_names = pd_splits['train'].features['label'].names
# pd_num_classes = len(pd_class_names)
# pd_id2label    = {i: n for i, n in enumerate(pd_class_names)}
# pd_label2id    = {n: i for i, n in pd_id2label.items()}

# print(f"   Train : {len(pd_splits['train'])} images")
# print(f"   Val   : {len(pd_splits['val'])}   images")
# print(f"   Test  : {len(pd_splits['test'])}  images")
# print(f"   Classes: {pd_num_classes}")

# # ── Compute class weights for PlantDoc ──────────────────────
# # PlantDoc is small (~2.5K images) and highly imbalanced —
# # this is even more critical than PlantVillage.
# pd_train_labels         = [s['label'] for s in pd_splits['train']]
# pd_class_weights        = compute_class_weight(
#     class_weight='balanced',
#     classes=np.arange(pd_num_classes),
#     y=pd_train_labels
# )
# pd_class_weights_tensor = torch.tensor(pd_class_weights, dtype=torch.float).to(device)

# print(f"\n⚖️  PlantDoc class weights (top 5 most imbalanced):")
# pd_weight_dict    = {pd_class_names[i]: round(w, 3) for i, w in enumerate(pd_class_weights)}
# pd_sorted_weights = sorted(pd_weight_dict.items(), key=lambda x: x[1], reverse=True)
# for name, w in pd_sorted_weights[:5]:
#     print(f"   {name:<45} weight = {w}")

# fig, ax = plt.subplots(figsize=(max(12, pd_num_classes * 0.5), 4))
# pd_short = [n.replace("___", "\n")[:18] for n in pd_class_names]
# ax.bar(pd_short, pd_class_weights,
#        color=['#e74c3c' if w > 1.5 else '#2ecc71' for w in pd_class_weights])
# ax.axhline(1.0, color='grey', linestyle='--', linewidth=1, label='Balanced = 1.0')
# ax.set_title("PlantDoc Class Weights  (red = underrepresented)", fontweight='bold')
# ax.set_ylabel("Weight"); ax.set_xticks(range(len(pd_short)))
# ax.set_xticklabels(pd_short, rotation=45, ha='right', fontsize=6)
# ax.legend(); plt.tight_layout()
# plt.savefig("pd_class_weights.png", dpi=150, bbox_inches='tight')
# plt.show()
# print("   Saved: pd_class_weights.png")

# #Visualize the samples for each dataset
# def show_class_samples(dataset, class_names, title, max_per_row=8):
#     shown, idx = set(), 0
#     n = len(class_names)
#     n_cols = min(n, max_per_row)
#     n_rows = (n + n_cols - 1) // n_cols

#     fig, axes = plt.subplots(n_rows, n_cols, figsize=(n_cols * 2.2, n_rows * 2.2))
#     axes = np.array(axes).flatten()

#     for sample in dataset:
#         lname = class_names[sample['label']]
#         if lname not in shown and idx < len(axes):
#             axes[idx].imshow(sample['image'])
#             axes[idx].set_title(lname.replace("___", "\n")[:20], fontsize=6)
#             axes[idx].axis('off')
#             shown.add(lname)
#             idx += 1
#         if len(shown) == n:
#             break

#     for ax in axes[idx:]:
#         ax.axis('off')

#     plt.suptitle(title, fontsize=13, fontweight='bold')
#     plt.tight_layout()
#     fname = title.replace(" ", "_") + "_samples.png"
#     plt.savefig(fname, dpi=150, bbox_inches='tight')
#     plt.show()
#     print(f"   Saved: {fname}")

# #Preprocessing
# print("\n🔧 Loading ViT processor ...")

# MODEL_NAME = "google/vit-base-patch16-224"   # 86M params vs 307M — 4x faster, ~2% accuracy difference
# processor  = ViTImageProcessor.from_pretrained(MODEL_NAME)

# image_mean = processor.image_mean
# image_std  = processor.image_std
# img_size   = processor.size["height"]   # 224
# normalize  = Normalize(mean=image_mean, std=image_std)

# # Heavy augmentation — makes model robust to real-world / Google images
# train_transforms = Compose([
#     RandomResizedCrop(img_size, scale=(0.5, 1.0)),   # aggressive crop
#     RandomHorizontalFlip(p=0.5),
#     RandomVerticalFlip(p=0.3),
#     RandomRotation(degrees=30),
#     ColorJitter(brightness=0.4, contrast=0.4,
#                 saturation=0.4, hue=0.1),
#     GaussianBlur(kernel_size=3, sigma=(0.1, 2.0)),
#     RandomPerspective(distortion_scale=0.3, p=0.4),  # handles angle variation
#     ToTensor(),
#     normalize,
# ])

# # No augmentation for val/test
# eval_transforms = Compose([
#     Resize(img_size),
#     CenterCrop(img_size),
#     ToTensor(),
#     normalize,
# ])

# def apply_train_transforms(examples):
#     examples["pixel_values"] = [
#         train_transforms(img.convert("RGB")) for img in examples["image"]
#     ]
#     return examples

# def apply_eval_transforms(examples):
#     examples["pixel_values"] = [
#         eval_transforms(img.convert("RGB")) for img in examples["image"]
#     ]
#     return examples

# print(f"✅ Processor loaded | Image size: {img_size}x{img_size}")

# #Colate Function
# def collate_fn(examples):
#     pixel_values = torch.stack([ex["pixel_values"] for ex in examples])
#     labels       = torch.tensor([ex["label"]        for ex in examples])
#     return {"pixel_values": pixel_values, "labels": labels}

# #Accuracy Metrics
# accuracy_metric = evaluate.load("accuracy")
# f1_metric       = evaluate.load("f1")

# def compute_metrics(eval_pred):
#     logits, labels = eval_pred
#     preds = np.argmax(logits, axis=-1)
#     acc   = accuracy_metric.compute(predictions=preds, references=labels)
#     # macro-F1 treats every class equally regardless of size — best metric for imbalanced datasets
#     f1    = f1_metric.compute(predictions=preds, references=labels, average="macro")
#     return {"accuracy": acc["accuracy"], "macro_f1": f1["f1"]}
# print("✅ Metrics: Accuracy + Macro-F1 | Class weights: computed | CV: not required")

# import torch.nn as nn
# def build_model(model_name, num_classes, id2label, label2id,
#                 pretrained_path=None, freeze_layers=6):
#     src = pretrained_path if pretrained_path else model_name
#     model = ViTForImageClassification.from_pretrained(
#         src,
#         num_labels=num_classes,
#         id2label=id2label,
#         label2id=label2id,
#         ignore_mismatched_sizes=True
#     )

#     # ── Freeze early encoder layers ──────────────────────────────
#     # Early ViT layers learn generic features (edges, textures) that
#     # transfer perfectly from ImageNet. Freezing them means we only
#     # train the top layers that learn disease-specific patterns.
#     # This cuts training time by ~50% with minimal accuracy loss.
#     if freeze_layers > 0:
#         frozen = 0
#         for name, param in model.named_parameters():
#             # Always freeze patch embedding and positional embeddings
#             if "embeddings" in name:
#                 param.requires_grad = False
#                 frozen += 1
#             # Freeze the first N encoder blocks
#             elif any(f"encoder.layer.{i}." in name for i in range(freeze_layers)):
#                 param.requires_grad = False
#                 frozen += 1

#         total     = sum(p.numel() for p in model.parameters())
#         trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
#         frozen_p  = sum(p.numel() for p in model.parameters() if not p.requires_grad)
#         print(f"   Frozen  layers : {freeze_layers} encoder blocks + embeddings")
#         print(f"   Frozen  params : {frozen_p:,}  ({100*frozen_p/total:.1f}%)")
#         print(f"   Trainable params: {trainable:,}  ({100*trainable/total:.1f}%)")

#     return model.to(device)


# # ── Weighted loss Trainer ────────────────────────────────────
# # HuggingFace Trainer uses plain CrossEntropy by default (no weights).
# # We subclass it to inject per-class weights so minority classes
# # receive a proportionally higher gradient signal.

# class WeightedTrainer(Trainer):
#     def __init__(self, *args, class_weights=None, **kwargs):
#         super().__init__(*args, **kwargs)
#         self.class_weights = class_weights   # 1-D tensor, one weight per class

#     def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
#         labels  = inputs.pop("labels")
#         outputs = model(**inputs)
#         logits  = outputs.logits

#         loss_fn = nn.CrossEntropyLoss(
#             weight=self.class_weights.to(logits.device)
#             if self.class_weights is not None else None
#         )
#         loss = loss_fn(logits, labels)
#         return (loss, outputs) if return_outputs else loss


# def get_training_args(output_dir, epochs, lr, batch_size=16):
#     import inspect
#     valid_args = inspect.signature(TrainingArguments.__init__).parameters

#     # ── Evaluation strategy key (renamed in newer transformers) ──
#     eval_key = "eval_strategy" if "eval_strategy" in valid_args else "evaluation_strategy"

#     # ── Warmup: use warmup_steps (ratio deprecated in v5.2+) ──
#     # 10% of total steps = warmup
#     steps_per_epoch  = 1000          # rough estimate; Trainer recalculates internally
#     warmup_steps_val = max(1, int(steps_per_epoch * epochs * 0.1))

#     base_kwargs = dict(
#         output_dir=output_dir,
#         per_device_train_batch_size=batch_size,
#         per_device_eval_batch_size=batch_size,
#         num_train_epochs=epochs,
#         learning_rate=lr,
#         warmup_steps=100,            # safe fixed value — Trainer adjusts LR schedule
#         lr_scheduler_type="cosine",
#         weight_decay=0.01,
#         fp16=torch.cuda.is_available(),
#         save_strategy="epoch",
#         save_total_limit=2,
#         load_best_model_at_end=True,
#         metric_for_best_model="accuracy",
#         greater_is_better=True,
#         logging_strategy="epoch",
#         report_to="none",
#         remove_unused_columns=False,
#         push_to_hub=False,
#         seed=42,
#     )
#     base_kwargs[eval_key] = "epoch"

#     # ── Drop any key not accepted by this version ──
#     safe_kwargs = {k: v for k, v in base_kwargs.items() if k in valid_args}
#     return TrainingArguments(**safe_kwargs)

# #Train on plant village dataset
# print("\n" + "="*60)
# print("🚀 STAGE 1: Training on PlantVillage (Large Clean Dataset)")
# print("="*60)

# # Apply transforms
# pv_splits['train'].set_transform(apply_train_transforms)
# pv_splits['val'].set_transform(apply_eval_transforms)
# pv_splits['test'].set_transform(apply_eval_transforms)

# # Verify DataLoader
# sample_dl = DataLoader(pv_splits['train'], collate_fn=collate_fn, batch_size=4)
# batch = next(iter(sample_dl))
# print(f"✅ DataLoader OK | batch shape: {batch['pixel_values'].shape}")

# # Build model
# model_stage1 = build_model(MODEL_NAME, pv_num_classes, pv_id2label, pv_label2id, freeze_layers=6)
# total     = sum(p.numel() for p in model_stage1.parameters())
# trainable = sum(p.numel() for p in model_stage1.parameters() if p.requires_grad)
# print(f"✅ Model loaded | Params: {total:,} total, {trainable:,} trainable")

# # Train  — using WeightedTrainer to handle class imbalance
# trainer_stage1 = WeightedTrainer(
#     model=model_stage1,
#     args=get_training_args(
#         output_dir="./stage1_output",
#         epochs=8,             # was 20 — EarlyStopping will stop sooner anyway
#         lr=2e-4,              # higher LR safe now since layers are frozen
#         batch_size=32         # larger batch = fewer steps = faster epoch
#     ),
#     train_dataset=pv_splits['train'],
#     eval_dataset=pv_splits['val'],
#     data_collator=collate_fn,
#     compute_metrics=compute_metrics,
#     class_weights=pv_class_weights_tensor,
#     callbacks=[EarlyStoppingCallback(early_stopping_patience=3)]  # stop sooner
# )

# train_result_1 = trainer_stage1.train()

# print(f"\n✅ Stage 1 Training Complete")
# print(f"   Loss    : {train_result_1.training_loss:.4f}")
# print(f"   Runtime : {train_result_1.metrics['train_runtime']:.0f}s")

# # Save Stage 1 model
# trainer_stage1.save_model("./plant_vit_stage1")
# processor.save_pretrained("./plant_vit_stage1")
# print("✅ Stage 1 model saved → ./plant_vit_stage1")

# print("\n📊 Evaluating Stage 1 on PlantVillage test set ...")

# test_out_1 = trainer_stage1.predict(pv_splits['test'])
# print(f"\n   Test Accuracy : {test_out_1.metrics.get('test_accuracy', 'N/A'):.4f}")
# print(f"   Test Loss     : {test_out_1.metrics.get('test_loss', 'N/A'):.4f}")

# y_true_1 = test_out_1.label_ids
# y_pred_1 = test_out_1.predictions.argmax(axis=1)

# print("\n📋 Classification Report (Stage 1 — PlantVillage):")
# print(classification_report(y_true_1, y_pred_1, target_names=pv_class_names))

# # Confusion Matrix Stage 1
# fig, ax = plt.subplots(figsize=(max(10, pv_num_classes), max(8, pv_num_classes - 2)))
# cm1 = confusion_matrix(y_true_1, y_pred_1)
# ConfusionMatrixDisplay(cm1, display_labels=pv_class_names).plot(
#     ax=ax, xticks_rotation=45, cmap='Blues', colorbar=True
# )
# ax.set_title("Stage 1 Confusion Matrix — PlantVillage", fontweight='bold')
# plt.tight_layout()
# plt.savefig("stage1_confusion_matrix.png", dpi=150, bbox_inches='tight')
# plt.show()

# # STEP 19: PLOT STAGE 1 TRAINING CURVES
# # ============================================================
# def plot_training_curves(trainer, title, save_name):
#     history    = trainer.state.log_history
#     tr_loss    = [(x['epoch'], x['loss'])          for x in history if 'loss'          in x and 'eval_loss' not in x]
#     ev_loss    = [(x['epoch'], x['eval_loss'])      for x in history if 'eval_loss'     in x]
#     ev_acc     = [(x['epoch'], x['eval_accuracy'])  for x in history if 'eval_accuracy' in x]

#     fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

#     if tr_loss: ax1.plot(*zip(*tr_loss), label='Train Loss',  color='royalblue', lw=2)
#     if ev_loss: ax1.plot(*zip(*ev_loss), label='Val Loss',    color='orangered', lw=2)
#     ax1.set_xlabel("Epoch"); ax1.set_ylabel("Loss")
#     ax1.set_title("Loss Curve"); ax1.legend(); ax1.grid(alpha=0.3)

#     if ev_acc:  ax2.plot(*zip(*ev_acc),  label='Val Accuracy', color='green', lw=2, marker='o')
#     ax2.set_xlabel("Epoch"); ax2.set_ylabel("Accuracy")
#     ax2.set_title("Validation Accuracy"); ax2.legend(); ax2.grid(alpha=0.3)

#     plt.suptitle(title, fontsize=13, fontweight='bold')
#     plt.tight_layout()
#     plt.savefig(save_name, dpi=150, bbox_inches='tight')
#     plt.show()
#     print(f"   Saved: {save_name}")

# plot_training_curves(trainer_stage1, "Stage 1 Training — PlantVillage", "stage1_curves.png")

# #Saving the trained model
# import shutil, os
# from google.colab import files

# # ── 1. Zip the trained model folder ────────────────────────
# print("📦 Zipping Stage 1 model...")
# shutil.make_archive("/content/plant_vit_stage1", 'zip', "./plant_vit_stage1")
# print("   ✅ plant_vit_stage1.zip created")

# # ── 2. Zip all plots and reports ───────────────────────────
# print("📦 Zipping all outputs...")
# output_files = [
#     "stage1_curves.png",
#     "stage1_confusion_matrix.png",
#     "pv_class_weights.png",
#     "PlantVillage_Class_Distribution.png",
#     "PlantVillage_Class_Samples_samples.png",
#     "stage2_classification_report.txt",
#     "classification_report.txt",
# ]

# os.makedirs("/content/all_outputs", exist_ok=True)

# # Copy model zip
# shutil.copy("/content/plant_vit_stage1.zip", "/content/all_outputs/")

# # Copy all plot/report files that exist
# for fname in output_files:
#     src = f"/content/{fname}"
#     if os.path.exists(src):
#         shutil.copy(src, "/content/all_outputs/")
#         print(f"   ✅ {fname}")
#     else:
#         print(f"   ⚠️  {fname} not found — skipping")

# # ── 3. Save everything to Google Drive ─────────────────────
# DRIVE_DIR = "/content/drive/MyDrive/PlantDiseaseModel_Stage1"
# os.makedirs(DRIVE_DIR, exist_ok=True)

# shutil.copytree("/content/all_outputs", DRIVE_DIR, dirs_exist_ok=True)
# print(f"\n✅ Everything saved to Google Drive: {DRIVE_DIR}")

# # ── 4. Also copy raw model folder to Drive (unzipped) ──────
# shutil.copytree(
#     "./plant_vit_stage1",
#     f"{DRIVE_DIR}/plant_vit_stage1_folder",
#     dirs_exist_ok=True
# )
# print(f"✅ Raw model folder also saved to Drive")

# # ── 5. Direct download to your PC ──────────────────────────
# print("\n📥 Starting direct downloads to your PC...")
# files.download("/content/plant_vit_stage1.zip")

# import torch.nn as nn
# print("\n" + "="*60)
# print("🌿 STAGE 2: Fine-tuning on PlantDoc (Real-World Dataset)")
# print("="*60)

# # Apply transforms to PlantDoc
# pd_splits['train'].set_transform(apply_train_transforms)
# pd_splits['val'].set_transform(apply_eval_transforms)
# pd_splits['test'].set_transform(apply_eval_transforms)

# # Load Stage 1 weights, replace head for PlantDoc classes
# model_stage2 = build_model(
#     MODEL_NAME,
#     pd_num_classes,
#     pd_id2label,
#     pd_label2id,
#     pretrained_path="/content/drive/MyDrive/PlantDiseaseModel_Stage1/plant_vit_stage1_folder",   # start from Stage 1 weights
#     freeze_layers=4                           # unfreeze more layers for domain adaptation
# )
# print(f"✅ Stage 2 model loaded from Stage 1 checkpoint")
# print(f"   PlantDoc classes: {pd_num_classes}")

# trainer_stage2 = WeightedTrainer(
#     model=model_stage2,
#     args=get_training_args(
#         output_dir="./stage2_output",
#         epochs=5,              # was 15 — fine-tuning needs fewer epochs
#         lr=1e-4,              # higher LR ok since base model trains faster
#         batch_size=16
#     ),
#     train_dataset=pd_splits['train'],
#     eval_dataset=pd_splits['val'],
#     data_collator=collate_fn,
#     compute_metrics=compute_metrics,
#     class_weights=pd_class_weights_tensor,          # ← weighted loss for PlantDoc
#     callbacks=[EarlyStoppingCallback(early_stopping_patience=4)]
# )

# train_result_2 = trainer_stage2.train()

# print(f"\n✅ Stage 2 Training Complete")
# print(f"   Loss    : {train_result_2.training_loss:.4f}")
# print(f"   Runtime : {train_result_2.metrics['train_runtime']:.0f}s")

# # Save Stage 2 (final model)
# trainer_stage2.save_model("./plant_vit_final")
# processor.save_pretrained("./plant_vit_final")
# print("✅ Final model saved → ./plant_vit_final")

# print("\n📊 Evaluating Stage 2 on PlantDoc test set ...")

# test_out_2 = trainer_stage2.predict(pd_splits['test'])
# print(f"\n   Test Accuracy : {test_out_2.metrics.get('test_accuracy', 'N/A'):.4f}")
# print(f"   Test Loss     : {test_out_2.metrics.get('test_loss', 'N/A'):.4f}")

# y_true_2 = test_out_2.label_ids
# y_pred_2 = test_out_2.predictions.argmax(axis=1)

# print("\n📋 Classification Report (Stage 2 — PlantDoc):")
# report2 = classification_report(y_true_2, y_pred_2, target_names=pd_class_names)
# print(report2)

# with open("stage2_classification_report.txt", "w") as f:
#     f.write(report2)

# # Confusion Matrix Stage 2
# fig, ax = plt.subplots(figsize=(max(10, pd_num_classes), max(8, pd_num_classes - 2)))
# cm2 = confusion_matrix(y_true_2, y_pred_2)
# ConfusionMatrixDisplay(cm2, display_labels=pd_class_names).plot(
#     ax=ax, xticks_rotation=45, cmap='Greens', colorbar=True
# )
# ax.set_title("Stage 2 Confusion Matrix — PlantDoc", fontweight='bold')
# plt.tight_layout()
# plt.savefig("stage2_confusion_matrix.png", dpi=150, bbox_inches='tight')
# plt.show()

# plot_training_curves(trainer_stage2, "Stage 2 Training — PlantDoc", "stage2_curves.png")


# #Prediction function
# print("\n🌐 Prediction functions ready ...")

# def load_final_model(model_dir="./plant_vit_final"):
#     """Load the saved final model — use this after training is done."""
#     mdl  = ViTForImageClassification.from_pretrained(model_dir).to(device)
#     proc = ViTImageProcessor.from_pretrained(model_dir)
#     id2l = mdl.config.id2label
#     mdl.eval()
#     print(f"✅ Model loaded from {model_dir} | {len(id2l)} classes")
#     return mdl, proc, id2l


# def preprocess_image(pil_image, proc):
#     transform = Compose([
#         Resize(proc.size["height"]),
#         CenterCrop(proc.size["height"]),
#         ToTensor(),
#         Normalize(mean=proc.image_mean, std=proc.image_std),
#     ])
#     return transform(pil_image.convert("RGB")).unsqueeze(0).to(device)


# def predict(pil_image, mdl, proc, id2l, top_k=3):
#     """Core prediction — works with any PIL image."""
#     mdl.eval()
#     tensor = preprocess_image(pil_image, proc)
#     with torch.no_grad():
#         logits = mdl(pixel_values=tensor).logits
#         probs  = torch.softmax(logits, dim=1)[0]
#     top_p, top_i = torch.topk(probs, k=min(top_k, len(id2l)))
#     return [
#         {"class": id2l[i.item()], "confidence": round(p.item() * 100, 2)}
#         for p, i in zip(top_p, top_i)
#     ]


# def predict_from_url(url, mdl, proc, id2l, top_k=3):
#     """Predict from any image URL (Google Images, Wikipedia, etc.)"""
#     try:
#         resp  = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
#         image = Image.open(BytesIO(resp.content)).convert("RGB")
#         print(f"   Image loaded from URL | size: {image.size}")
#     except Exception as e:
#         print(f"   ❌ Could not load URL: {e}")
#         return None, None
#     return predict(image, mdl, proc, id2l, top_k), image


# def predict_from_file(filepath, mdl, proc, id2l, top_k=3):
#     """Predict from a local image file."""
#     try:
#         image = Image.open(filepath).convert("RGB")
#         print(f"   Image loaded: {filepath} | size: {image.size}")
#     except Exception as e:
#         print(f"   ❌ Could not load file: {e}")
#         return None, None
#     return predict(image, mdl, proc, id2l, top_k), image


# def show_prediction(results, pil_image, title="Plant Disease Prediction"):
#     """Show image + top-k predictions as a styled bar chart."""
#     fig, (ax_img, ax_bar) = plt.subplots(1, 2, figsize=(13, 5))

#     ax_img.imshow(pil_image)
#     ax_img.axis('off')
#     ax_img.set_title("Input Image", fontsize=12)

#     classes = [r["class"].replace("___", "\n").replace("_", " ") for r in results]
#     confs   = [r["confidence"] for r in results]
#     colors  = ["#2ecc71"] + ["#3498db"] * (len(results) - 1)   # green for top-1

#     bars = ax_bar.barh(classes[::-1], confs[::-1], color=colors[::-1],
#                        edgecolor='white', height=0.5)
#     ax_bar.set_xlabel("Confidence (%)", fontsize=11)
#     ax_bar.set_title("Top Predictions", fontsize=12)
#     ax_bar.set_xlim(0, 110)
#     ax_bar.grid(axis='x', alpha=0.3)

#     for bar, conf in zip(bars, confs[::-1]):
#         ax_bar.text(conf + 1.5, bar.get_y() + bar.get_height() / 2,
#                     f"{conf:.1f}%", va='center', fontsize=11, fontweight='bold')

#     plt.suptitle(title, fontsize=14, fontweight='bold')
#     plt.tight_layout()
#     plt.savefig("prediction_result.png", dpi=150, bbox_inches='tight')
#     plt.show()

# #Prediction on a sample test data
# print("\n🔍 Sample predictions on PlantDoc test images ...")

# model_stage2.eval()
# n_show = min(8, len(pd_splits['test']))
# fig, axes = plt.subplots(2, 4, figsize=(18, 9))
# axes = axes.flatten()

# raw_test = pd_splits['test']   # untransformed — we call predict() directly
# for i in range(n_show):
#     sample    = pd_splits['test'][i]   # gets raw PIL before transform
#     # Re-fetch raw image from the original split (no transform applied yet)
#     raw_split = DatasetDict({'test': pd_splits['test']})
#     pil_img   = pd_splits['test'].features   # just checking features exist

#     # Directly get PIL image from dataset
#     raw_item   = pd_dataset['train'][i] if not PD_HAS_SPLIT else pd_dataset['test'][i]
#     pil_image  = raw_item['image'].convert("RGB")
#     true_label = pd_class_names[raw_item['label']]

#     results    = predict(pil_image, model_stage2, processor, pd_id2label, top_k=1)
#     pred_label = results[0]['class']
#     confidence = results[0]['confidence']
#     correct    = pred_label == true_label

#     axes[i].imshow(pil_image)
#     color = "#27ae60" if correct else "#e74c3c"
#     axes[i].set_title(
#         f"✅ True: {true_label[:20]}\nPred: {pred_label[:20]}\n{confidence:.1f}%"
#         if correct else
#         f"❌ True: {true_label[:20]}\nPred: {pred_label[:20]}\n{confidence:.1f}%",
#         fontsize=7, color=color, fontweight='bold'
#     )
#     axes[i].axis('off')
#     for spine in axes[i].spines.values():
#         spine.set_edgecolor(color)
#         spine.set_linewidth(3)

# for ax in axes[n_show:]:
#     ax.axis('off')

# correct_p = mpatches.Patch(color='#27ae60', label='Correct')
# wrong_p   = mpatches.Patch(color='#e74c3c', label='Wrong')
# fig.legend(handles=[correct_p, wrong_p], loc='lower center', ncol=2, fontsize=11)
# plt.suptitle("Stage 2 — PlantDoc Test Predictions", fontsize=14, fontweight='bold')
# plt.tight_layout()
# plt.savefig("test_predictions.png", dpi=150, bbox_inches='tight')
# plt.show()

# #Google image preidiction
# print("\n" + "="*60)
# print("🌐 DEMO: Predicting from a Google-level image URL")
# print("="*60)

# # Load the final saved model
# final_model, final_processor, final_id2label = load_final_model("./plant_vit_final")

# # --- Paste any Google image URL here ---
# TEST_URL = "https://www.canr.msu.edu/contentAsset/image/2583e465-1759-4c11-b3a2-859823e1141b/fileAsset/filter/Resize,Jpeg/resize_w/750/jpeg_q/80"

# results, pil_img = predict_from_url(TEST_URL, final_model, final_processor, final_id2label, top_k=3)

# if results:
#     print("\n🌿 Prediction Results:")
#     for rank, r in enumerate(results, 1):
#         print(f"   #{rank}  {r['class']:<40} → {r['confidence']:.1f}%")
#     show_prediction(results, pil_img, "Google Image Prediction")

# import shutil

# DRIVE_SAVE_DIR = "/content/drive/MyDrive/PlantDiseaseModel"
# os.makedirs(DRIVE_SAVE_DIR, exist_ok=True)

# # Copy model
# shutil.copytree("./plant_vit_final", f"{DRIVE_SAVE_DIR}/plant_vit_final", dirs_exist_ok=True)

# # Copy all plots and reports
# for fname in [
#     "stage1_curves.png", "stage2_curves.png",
#     "stage1_confusion_matrix.png", "stage2_confusion_matrix.png",
#     "PlantVillage_Class_Distribution.png", "PlantDoc_Class_Samples_samples.png",
#     "test_predictions.png", "prediction_result.png",
#     "stage2_classification_report.txt"
# ]:
#     src = f"/content/{fname}"
#     if os.path.exists(src):
#         shutil.copy(src, DRIVE_SAVE_DIR)

# print(f"✅ All outputs saved to Google Drive: {DRIVE_SAVE_DIR}")

