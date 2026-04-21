"""
Quick test script for voice recording and transcription.
Run this to verify voice module works.
"""

import asyncio
import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.capabilities.voice.audio_recorder import AudioRecorder
from src.capabilities.voice.speech_to_text import SpeechToText
from src.utils.logger import get_logger

logger = get_logger(__name__)


async def test_voice():
    """Test voice recording and transcription."""
    print("\n🎤 Voice Module Test\n")
    print("=" * 50)
    
    # List available microphones
    recorder = AudioRecorder()
    devices = recorder.list_devices()
    
    print("\n📋 Available Microphones:")
    for i, device in enumerate(devices):
        print(f"  [{i}] {device['name']}")
    
    print("\n" + "=" * 50)
    print("\n🎙️ Recording will start in 3 seconds...")
    print("   Speak clearly, and I'll stop when you're silent.")
    print("   Press Ctrl+C to cancel.\n")
    
    await asyncio.sleep(3)
    
    try:
        # Record audio
        print("🔴 Recording... (speak now)")
        audio = await recorder.record_until_silence(max_duration=10.0)
        
        print(f"\n✅ Recorded {audio.duration:.2f} seconds of audio")
        
        # Transcribe
        print("\n📝 Transcribing...")
        stt = SpeechToText()
        text = await stt.transcribe(audio)
        
        print("\n" + "=" * 50)
        print(f"\n📄 Transcription:\n\n  \"{text}\"\n")
        print("=" * 50)
        
        # Save recording for reference
        audio.save(Path("test_recording.wav"))
        print("\n💾 Recording saved to: test_recording.wav")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Cancelled")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        logger.exception("Voice test failed")
    finally:
        recorder.close()


if __name__ == "__main__":
    asyncio.run(test_voice())