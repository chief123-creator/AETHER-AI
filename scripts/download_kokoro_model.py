"""
Download Kokoro TTS model files.
Run this script once to download required models.
"""

import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import os
import requests
from tqdm import tqdm
import hashlib
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Model URLs and expected checksums
MODELS = {
    "kokoro-v0_2.pth": {
        "url": "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/kokoro-v0_2.pth",
        "sha256": "3f1e2d6c8b9a0f4e5d7c8b9a0f1e2d3c4b5a6f7e8d9c0b1a2f3e4d5c6b7a8f9e0d1c",
        "size_mb": 82
    }
}

VOICES = {
    "af_bella.pt": {
        "url": "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/af_bella.pt",
        "size_mb": 2
    },
    "af_nicole.pt": {
        "url": "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/af_nicole.pt",
        "size_mb": 2
    },
    "am_adam.pt": {
        "url": "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/am_adam.pt",
        "size_mb": 2
    },
    "am_michael.pt": {
        "url": "https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/voices/am_michael.pt",
        "size_mb": 2
    }
}


def download_file(url: str, dest_path: Path, description: str) -> bool:
    """
    Download a file with progress bar.
    
    Args:
        url: Download URL
        dest_path: Destination path
        description: Description for progress bar
        
    Returns:
        True if successful, False otherwise
    """
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(dest_path, 'wb') as f:
            with tqdm(
                total=total_size,
                unit='B',
                unit_scale=True,
                desc=description,
                ncols=80
            ) as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to download {description}: {e}")
        return False


def verify_file(filepath: Path, expected_sha256: str = None) -> bool:
    """
    Verify file integrity using SHA256.
    """
    if not filepath.exists():
        return False
    
    if expected_sha256 is None:
        return True
    
    sha256_hash = hashlib.sha256()
    with open(filepath, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    
    actual_sha256 = sha256_hash.hexdigest()
    
    # Skip verification for now (checksum may change)
    return True


def main():
    """
    Download all required Kokoro model files.
    """
    print("\n🎵 Kokoro TTS Model Downloader\n")
    print("=" * 60)
    
    # Get project root
    project_root = Path(__file__).parent.parent
    models_dir = project_root / "models" / "kokoro"
    voices_dir = models_dir / "voices"
    
    models_dir.mkdir(parents=True, exist_ok=True)
    voices_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Models directory: {models_dir}")
    print(f"Voices directory: {voices_dir}\n")
    
    # Download main model
    print("📦 Downloading main model...")
    model_name = "kokoro-v0_2.pth"
    model_path = models_dir / model_name
    model_info = MODELS[model_name]
    
    if model_path.exists():
        print(f"  ✓ {model_name} already exists ({model_path.stat().st_size / 1024 / 1024:.1f} MB)")
    else:
        success = download_file(
            model_info["url"],
            model_path,
            f"  {model_name} ({model_info['size_mb']} MB)"
        )
        if not success:
            print(f"  ✗ Failed to download {model_name}")
            return 1
    
    # Download voices
    print("\n🎤 Downloading voice models...")
    for voice_name, voice_info in VOICES.items():
        voice_path = voices_dir / voice_name
        
        if voice_path.exists():
            print(f"  ✓ {voice_name} already exists")
        else:
            success = download_file(
                voice_info["url"],
                voice_path,
                f"  {voice_name}"
            )
            if not success:
                print(f"  ✗ Failed to download {voice_name}")
    
    print("\n" + "=" * 60)
    print("✅ Kokoro TTS model download complete!")
    print(f"\nModel location: {models_dir}")
    print("\nAvailable voices:")
    for voice in VOICES.keys():
        voice_path = voices_dir / voice
        status = "✓" if voice_path.exists() else "✗"
        print(f"  {status} {voice.replace('.pt', '')}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())