import os, shutil, random
print("1 - Starting")

import torch
print("2 - Torch imported")

import timm
print("3 - timm imported")

import cv2
print("4 - cv2 imported")

print("All imports done")
import torch.nn as nn
import torch.optim as optim
from torchvision import transforms
from PIL import Image
import numpy as np


SOURCE_DIR = "C:/crop_disease_management/ViT_Plant_Disease/plantvillage/color"
DEST_DIR = "C:/crop_disease_management/ViT_Plant_Disease/PlantVillage_Split"
print("Script started")

# if not os.path.exists(SOURCE_DIR):
#     print("SOURCE NOT FOUND")
# else:
#     print("Source found")

# splits = {"train": 0.7, "val": 0.15, "test": 0.15}

# random.seed(42)

# for split in splits:
#     os.makedirs(os.path.join(DEST_DIR, split), exist_ok=True)
# for class_name in os.listdir(SOURCE_DIR):
#     class_path = os.path.join(SOURCE_DIR, class_name)
#     if not os.path.isdir(class_path):
#         continue
#     images = os.listdir(class_path)
#     random.shuffle(images)

        
#     n = len(images)
#     n_train = int(n * splits["train"])
#     n_val = int(n * splits["val"])

#     split_map = {
#         "train": images[:n_train],
#         "val": images[n_train:n_train+n_val],
#         "test": images[n_train+n_val:]
#     }

#     for split, imgs in split_map.items():
#         dest = os.path.join(DEST_DIR, split, class_name)
#         os.makedirs(dest, exist_ok=True)
#         for img in imgs:
#             shutil.copy(os.path.join(class_path, img),
#                         os.path.join(dest, img))


train_dir = "C:/crop_disease_management/ViT_Plant_Disease/PlantVillage_Split/train"
val_dir   = "C:/crop_disease_management/ViT_Plant_Disease/PlantVillage_Split/val"
test_dir  = "C:/crop_disease_management/ViT_Plant_Disease/PlantVillage_Split/test"

class ViTPlantDisease(nn.Module):
    def __init__(self, num_classes):
        super().__init__()

        self.backbone = timm.create_model(
            "vit_base_patch16_224",
            pretrained=False,
            num_classes=num_classes
        )

    def forward(self, x):
        return self.backbone(x)

device = "cuda" if torch.cuda.is_available() else "cpu"

NUM_CLASSES = 38  # from your PlantVillage list (0–37)

model = ViTPlantDisease(NUM_CLASSES)
model.load_state_dict(torch.load("vit_plant_disease.pth", map_location=device))
model.to(device)
model.eval()

print("✅ Model loaded successfully")
class_names = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___healthy",
    "Blueberry___healthy",
    "Cherry___Powdery_mildew",
    "Cherry___healthy",
    "Corn___Cercospora_leaf_spot",
    "Corn___Common_rust",
    "Corn___Northern_Leaf_Blight",
    "Corn___healthy",
    "Grape___Black_rot",
    "Grape___Esca",
    "Grape___Leaf_blight",
    "Grape___healthy",
    "Orange___Haunglongbing",
    "Peach___Bacterial_spot",
    "Peach___healthy",
    "Pepper___Bacterial_spot",
    "Pepper___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Raspberry___healthy",
    "Soybean___healthy",
    "Squash___Powdery_mildew",
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites",
    "Tomato___Target_Spot",
    "Tomato___Yellow_Leaf_Curl_Virus",
    "Tomato___Mosaic_virus",
    "Tomato___healthy"
]

from torchvision import transforms
from PIL import Image


transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

def predict_image(image_path):
    image = Image.open(image_path).convert("RGB")
    image = transform(image).unsqueeze(0).to(device)


    with torch.no_grad():
        outputs = model(image)
        pred_idx = outputs.argmax(dim=1).item()

    label = class_names[pred_idx]
    plant, disease = label.split("___")

    return plant, disease

image_path = "C:\crop_disease_management\ViT_Plant_Disease\PlantVillage_Split\test\Tomato___Early_blight\0d5f65a3-b32f-4565-b63a-c6da73c1322b___RS_Erly.B 8310.JPG"

plant, disease = predict_image(image_path)

print("🌱 Plant:", plant)
print("🦠 Disease:", disease)

