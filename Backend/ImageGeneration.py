import os
import sys
import json
import asyncio
from random import randint
from time import sleep
from PIL import Image
import requests
from dotenv import dotenv_values

# -------------------------------
# Paths and Environment variables
# -------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
HuggingFaceAPIkey = env_vars.get("HuggingFaceAPIkey")

API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
headers = {"Authorization": f"Bearer {HuggingFaceAPIkey}"} if HuggingFaceAPIkey else {}

def open_images(prompt):
    folder_path = os.path.join(BASE_DIR, "Data")
    clean_prompt = prompt.replace(" ", "_")
    files = [f"{clean_prompt}{i}.jpg" for i in range(1, 5)]

    for jpg_file in files:
        image_path = os.path.join(folder_path, jpg_file)
        if os.path.exists(image_path):
            try:
                img = Image.open(image_path)
                img.show()
                sleep(0.5)
            except IOError:
                pass

async def query_hf(payload):
    response = await asyncio.to_thread(requests.post, API_URL, headers=headers, json=payload, timeout=45)
    if response.status_code != 200:
        raise RuntimeError(f"HuggingFace API failed with status {response.status_code}")
    return response.content

async def generate_images(prompt: str):
    data_dir = os.path.join(BASE_DIR, "Data")
    os.makedirs(data_dir, exist_ok=True)
    clean_prompt = "".join(c for c in prompt if c.isalnum() or c in (" ", "_")).strip().replace(" ", "_")

    tasks = []
    # Generate 2 images for faster completion
    for i in range(1, 3):
        payload = {
            "inputs": f"{prompt}, 4k resolution, high quality, photorealistic, seed={randint(0, 1000000)}",
        }
        tasks.append(query_hf(payload))

    results = await asyncio.gather(*tasks, return_exceptions=True)
    saved_paths = []
    for idx, res in enumerate(results):
        if isinstance(res, bytes):
            filepath = os.path.join(data_dir, f"{clean_prompt}{idx+1}.jpg")
            with open(filepath, "wb") as f:
                f.write(res)
            saved_paths.append(filepath)

    return saved_paths

def GenerateImages(prompt: str):
    try:
        saved = asyncio.run(generate_images(prompt))
        if saved:
            open_images(prompt)
            return True
    except Exception as e:
        print(f"[ERROR in GenerateImages] {e}")
    return False

# -------------------------------
# Standalone watcher loop
# -------------------------------
if __name__ == "__main__":
    status_file = os.path.join(BASE_DIR, "Frontend", "Files", "ImageGeneration.data")
    while True:
        try:
            if os.path.exists(status_file):
                with open(status_file, "r", encoding="utf-8") as f:
                    data = f.read().strip()
                if data and "," in data:
                    prompt, status = data.split(",", 1)
                    if status.strip().lower() == "true":
                        print(f"Generating images for: {prompt}...")
                        GenerateImages(prompt=prompt.strip())
                        with open(status_file, "w", encoding="utf-8") as f:
                            f.write("False,False")
            sleep(1)
        except KeyboardInterrupt:
            break
        except Exception:
            sleep(1)
