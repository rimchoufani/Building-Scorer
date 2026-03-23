import os
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'

import torch
import numpy as np
from PIL import Image
import cv2
from transformers import AutoImageProcessor, SegformerForSemanticSegmentation
import open_clip
import os

class IntegratedFacadeAnalyzer:
    def __init__(self, device=None):
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
            
        print(f"Initializing Integrated Analyzer on {self.device}")
        
        # 1. Element Segmentation Model (CMP Facade)
        self.seg_model_name = "Xpitfire/segformer-finetuned-segments-cmp-facade"
        self.processor = AutoImageProcessor.from_pretrained(self.seg_model_name, use_fast=False)
        self.seg_model = SegformerForSemanticSegmentation.from_pretrained(self.seg_model_name).to(self.device)
        self.seg_model.eval()
        
        # 2. Vegetation Segmentation Model (ADE20K)
        # ADE20K classes: 4: tree, 9: grass, 17: plant, 66: flower
        self.veg_model_name = "nvidia/segformer-b0-finetuned-ade-512-512"
        self.veg_processor = AutoImageProcessor.from_pretrained(self.veg_model_name, use_fast=False)
        self.veg_model = SegformerForSemanticSegmentation.from_pretrained(self.veg_model_name).to(self.device)
        self.veg_model.eval()
        self.VEG_CLASSES = [4, 9, 17, 66] # tree, grass, plant, flower
        
        # Mapping for CMP classes based on Xpitfire/cmp-facade config
        self.FACADE_CLASS = 2
        self.WINDOW_CLASS = 3
        self.CORNICE_CLASS = 5
        self.SILL_CLASS = 6
        self.BALCONY_CLASS = 7
        self.BLIND_CLASS = 8
        
        # 3. Material & Vegetation Identification Model (CLIP)
        self.clip_model, _, self.clip_preprocess = open_clip.create_model_and_transforms(
            'ViT-B-32', 
            pretrained='laion2b_s34b_b79k'
        )
        self.clip_model = self.clip_model.to(self.device)
        self.clip_tokenizer = open_clip.get_tokenizer('ViT-B-32')
        
        # FaMatMuc material classes
        self.material_labels = ["Plaster", "Brick", "Stone", "Concrete", "Glass", "Timber"]
        self.material_prompts = [f"a facade made of {m.lower()}" for m in self.material_labels]
        
        # Vegetation type classes
        self.veg_type_labels = ["Green Wall", "Climbing Plants", "Potted Plants", "Trees/Bushes in front"]
        self.veg_type_prompts = [
            "a vertical green wall on a building",
            "climbing plants or ivy growing on a facade",
            "potted plants or balcony greenery",
            "trees or bushes positioned in front of a facade"
        ]
        
        # Combine and tokenize all prompts
        self.all_prompts = self.material_prompts + self.veg_type_prompts
        self.all_tokens = self.clip_tokenizer(self.all_prompts).to(self.device)

    def analyze(self, image_pil):
        """
        Performs full analysis: Elements, Materials, Vegetation, WWR, and Shading.
        """
        original_size = image_pil.size # (W, H)
        
        # --- PHASE 1: Element Segmentation (CMP) ---
        inputs = self.processor(images=image_pil, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.seg_model(**inputs)
            upsampled_logits = torch.nn.functional.interpolate(
                outputs.logits, size=(original_size[1], original_size[0]), mode="bilinear", align_corners=False
            )
            pred_seg = upsampled_logits.argmax(dim=1)[0].cpu().numpy()
            
        # --- PHASE 1.5: Vegetation Segmentation (ADE20K) ---
        veg_inputs = self.veg_processor(images=image_pil, return_tensors="pt").to(self.device)
        with torch.no_grad():
            veg_outputs = self.veg_model(**veg_inputs)
            veg_upsampled = torch.nn.functional.interpolate(
                veg_outputs.logits, size=(original_size[1], original_size[0]), mode="bilinear", align_corners=False
            )
            veg_seg = veg_upsampled.argmax(dim=1)[0].cpu().numpy()
            
        # Create a binary vegetation mask from ADE20K classes
        veg_mask = np.isin(veg_seg, self.VEG_CLASSES)
        
        # --- PHASE 2: CLIP Classification (Materials & Veg Types) ---
        image_input = self.clip_preprocess(image_pil).unsqueeze(0).to(self.device)
        with torch.no_grad():
            image_features = self.clip_model.encode_image(image_input)
            text_features = self.clip_model.encode_text(self.all_tokens)
            
            image_features /= image_features.norm(dim=-1, keepdim=True)
            text_features /= text_features.norm(dim=-1, keepdim=True)
            
            similarity = (100.0 * image_features @ text_features.T).softmax(dim=-1)
            scores = similarity[0].cpu().numpy()
            
        # Split scores back into materials and vegetation types
        num_mats = len(self.material_labels)
        mat_scores = scores[:num_mats]
        veg_scores = scores[num_mats:]
        
        detected_materials = []
        for i, score in enumerate(mat_scores):
            detected_materials.append({"material": self.material_labels[i], "confidence": float(score)})
        detected_materials = sorted(detected_materials, key=lambda x: x["confidence"], reverse=True)
            
        detected_veg_types = []
        for i, score in enumerate(veg_scores):
            detected_veg_types.append({"type": self.veg_type_labels[i], "confidence": float(score)})
        detected_veg_types = sorted(detected_veg_types, key=lambda x: x["confidence"], reverse=True)
            
        # --- PHASE 3: Metrics Calculation ---
        unique_classes, counts = np.unique(pred_seg, return_counts=True)
        class_pixels = dict(zip(unique_classes, counts))
        
        facade_pixels = class_pixels.get(self.FACADE_CLASS, 0)
        window_pixels = class_pixels.get(self.WINDOW_CLASS, 0)
        shading_pixels = (
            class_pixels.get(self.BALCONY_CLASS, 0) +
            class_pixels.get(self.BLIND_CLASS, 0)
        )
        
        # Total Facade Area (Opaque Wall + Windows)
        # Note: If vegetation is present, it might overlap with wall/window in reality.
        # But for this model, we treat vegetation as a separate layer.
        total_facade_area = facade_pixels + window_pixels
        
        # WWR % = window / (window + wall)
        wwr = (window_pixels / total_facade_area * 100.0) if total_facade_area > 0 else 0.0
        
        # Shading % = shading / wall
        shading_coverage = (shading_pixels / facade_pixels * 100.0) if facade_pixels > 0 else 0.0
        
        # Vegetation Cover Data
        veg_pixels = np.sum(veg_mask)
        veg_cover_ratio = (veg_pixels / total_facade_area * 100.0) if total_facade_area > 0 else 0.0
        
        # --- PHASE 4: Visualization ---
        num_labels = self.seg_model.config.num_labels
        palette = np.zeros((num_labels, 3), dtype=np.uint8)
        
        # Define specific colors for known facade classes
        if self.FACADE_CLASS < num_labels: palette[self.FACADE_CLASS] = [200, 200, 200]
        if self.WINDOW_CLASS < num_labels: palette[self.WINDOW_CLASS] = [100, 150, 255]
        if self.BALCONY_CLASS < num_labels: palette[self.BALCONY_CLASS] = [255, 100, 100]
        if self.CORNICE_CLASS < num_labels: palette[self.CORNICE_CLASS] = [255, 200, 0]
        if self.BLIND_CLASS < num_labels: palette[self.BLIND_CLASS] = [150, 100, 255]
        if self.SILL_CLASS < num_labels: palette[self.SILL_CLASS] = [100, 255, 150]
        
        # Fill rest with random colors
        for i in range(num_labels):
            if np.all(palette[i] == 0) and i != 0:
                palette[i] = np.random.randint(50, 200, 3)
        
        color_mask = palette[pred_seg]
        
        # Highlight vegetation in Green (e.g., [0, 255, 0])
        # We overlay the vegetation mask on the color mask
        color_mask[veg_mask] = [34, 139, 34] # Forest Green
        
        overlay = cv2.addWeighted(np.array(image_pil), 0.6, color_mask, 0.4, 0)
        
        return {
            "metrics": {
                "wwr_percent": float(wwr),
                "shading_coverage_percent": float(shading_coverage),
                "veg_cover_percent": float(veg_cover_ratio),
                "pixel_counts": {
                    "wall": int(facade_pixels),
                    "window": int(window_pixels),
                    "shading": int(shading_pixels),
                    "vegetation": int(veg_pixels)
                },
                "detected_materials": detected_materials,
                "detected_veg_types": detected_veg_types
            },
            "visuals": {
                "mask": Image.fromarray(color_mask),
                "overlay": Image.fromarray(overlay)
            }
        }
